"""2026-09-04: pin configuration ownership (§3) using synthetic temporary homes.

Expected policy/state values are authored fixtures; json independently
reads generated files. Live harness execution and remote service health are separate.
Run: agent/.venv/bin/python -m unittest discover -s agent/tests -p 'test_*.py'
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from agent_config import Layout, agent_inventory, check_mcp, installed_issues, skill_inventory, sync, unowned


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = Path(__file__).resolve().parents[1]
        self.agent = self.root / "repo/agent"
        shutil.copytree(source, self.agent, ignore=shutil.ignore_patterns(".venv", "local", "__pycache__"))
        self.destination = self.root / "destination"
        playbook = self.root / "playbook"
        skill = playbook / "skills/house-fixture/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: house-fixture\ndescription: Synthetic engineering procedure\n---\n")
        self.layout = Layout(self.agent, self.destination, playbook)
        for name in self.layout.packages():
            for item in ("ponytail", "ponytail-review", "ponytail-unselected"):
                package = self.destination / ".local/share/agent-skills" / name / f"skills/{item}/SKILL.md"
                package.parent.mkdir(parents=True)
                package.write_text(f"---\nname: {item}\ndescription: Synthetic package skill\n---\n")

    def write_json(self, relative, value):
        path = self.destination / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def run_sync(self):
        with redirect_stdout(io.StringIO()):
            sync(self.layout)

    def test_claude_and_shared_discovery_resolve_identical_skill_sources(self):
        self.run_sync()
        for name in ("house-fixture", "mcp-authoring"):
            claude = self.destination / ".claude/skills" / name
            shared = self.destination / ".agents/skills" / name
            self.assertEqual(claude.resolve(), shared.resolve())
        settings = json.loads((self.destination / ".claude/settings.json").read_text())
        self.assertIs(settings["enabledPlugins"]["agentic-rules@agentic-rules"], False)
        self.assertFalse((self.destination / ".claude/skills").is_symlink())

    def test_claude_file_tools_allow_every_path_in_rendered_settings(self):
        self.run_sync()
        settings = json.loads((self.destination / ".claude/settings.json").read_text())
        self.assertTrue({"Read", "Write", "Edit", "Glob", "Grep"}
                        <= set(settings["permissions"]["allow"]))

    def test_claude_subagents_link_per_file_and_retire_removed_ones(self):
        self.run_sync()
        agents_root = self.destination / ".claude/agents"
        self.assertFalse(agents_root.is_symlink())
        for name in ("researcher-opus", "builder-sonnet", "refactorer-opus"):
            target = agents_root / f"{name}.md"
            self.assertEqual(target.resolve(), (self.agent / "agents" / f"{name}.md").resolve())
        self.assertFalse((agents_root / "README.md").exists())
        (self.agent / "agents/builder-sonnet.md").unlink()
        self.run_sync()
        self.assertFalse((agents_root / "builder-sonnet.md").is_symlink())
        self.assertEqual(installed_issues(self.layout), [])

    def test_subagent_frontmatter_is_validated(self):
        path = self.agent / "agents/builder-sonnet.md"
        path.write_text("---\nname: builder-sonnet\ndescription: x\nmodel: haiku\n---\n")
        with self.assertRaisesRegex(ValueError, "opus or sonnet"):
            agent_inventory(self.agent / "agents")
        path.write_text("---\nname: other\ndescription: x\nmodel: sonnet\n---\n")
        with self.assertRaisesRegex(ValueError, "match its filename"):
            agent_inventory(self.agent / "agents")
        (self.agent / "skills/nope").mkdir()
        path.write_text("---\nname: builder-sonnet\ndescription: x\nmodel: sonnet\nskills: [ponytail, nope]\n---\n")
        installed = {child.name for child in (self.agent / "skills").iterdir() if child.is_dir()} - {"nope"}
        with self.assertRaisesRegex(ValueError, "not installed: nope"):
            agent_inventory(self.agent / "agents", installed)

    def test_missing_skill_package_cannot_pass_installed_validation(self):
        self.run_sync()
        shutil.rmtree(self.destination / ".local/share/agent-skills/ponytail")
        with redirect_stdout(io.StringIO()):
            self.assertIn("skill package ponytail is missing; run install-agent-tools.sh",
                          installed_issues(self.layout))

    def test_skill_package_skills_share_discovery_links(self):
        self.run_sync()
        source = self.destination / ".local/share/agent-skills/ponytail/skills/ponytail-review"
        for root in (".claude/skills", ".agents/skills"):
            self.assertEqual((self.destination / root / "ponytail-review").resolve(), source.resolve())
            self.assertFalse((self.destination / root / "ponytail-unselected").is_symlink())

    def test_unknown_or_unselected_package_skills_fail_validation(self):
        path = self.agent / "skill-packages.json"
        for skills, message in ((["ponytail-typo"], "no skill named ponytail-typo"), ([], "non-empty")):
            path.write_text(json.dumps({"ponytail": {"repo": "fixture", "skills": skills}}))
            with self.assertRaisesRegex(ValueError, message):
                self.run_sync()

    def test_claude_mods_link_and_retire(self):
        self.run_sync()
        target = self.destination / ".claude/skills/draft-block"
        self.assertEqual(target.resolve(), (self.agent / "claude/mods/draft-block").resolve())
        self.assertFalse((self.destination / ".agents/skills/draft-block").is_symlink())
        shutil.rmtree(self.agent / "claude/mods/draft-block")
        self.run_sync()
        self.assertFalse(target.is_symlink())

    def test_missing_playbook_cannot_pass_installed_validation(self):
        self.run_sync()
        shutil.rmtree(self.layout.playbook)
        with redirect_stdout(io.StringIO()):
            self.assertTrue(any("playbook is missing" in x for x in installed_issues(self.layout)))

    def test_malformed_late_live_input_writes_nothing(self):
        self.write_json(".claude/settings.json", {"theme": "untouched"})
        self.write_json(".claude.json", {"mcpServers": "not-an-object"})
        before = (self.destination / ".claude/settings.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "mcpServers must be an object"):
            self.run_sync()
        self.assertEqual((self.destination / ".claude/settings.json").read_bytes(), before)
        self.assertFalse(self.layout.local.exists())

    def test_policy_wins_and_unknown_runtime_fields_survive(self):
        self.write_json(".pi/agent/settings.json", {
            "defaultModel": "runtime-conflict", "theme": "user-theme",
            "futureProviderState": {"revision": 7},
        })
        self.run_sync()
        actual = json.loads((self.destination / ".pi/agent/settings.json").read_text())
        expected = json.loads((self.agent / "pi/settings.json").read_text())
        self.assertEqual(actual["defaultModel"], expected["defaultModel"])
        self.assertEqual(actual["theme"], "user-theme")
        self.assertEqual(actual["futureProviderState"], {"revision": 7})
        overlay = json.loads((self.agent / "local/pi-settings.local.json").read_text())
        self.assertNotIn("defaultModel", overlay)

    def test_nested_overlays_cannot_replace_canonical_permissions(self):
        policy = {"permissions": {"allow": ["read"], "deny": ["write"]}}
        state = {"permissions": {"allow": ["everything"], "newRuntimeState": True}}
        self.assertEqual(unowned(policy, state), {"permissions": {"newRuntimeState": True}})

    def test_managed_mcp_removal_preserves_unmanaged_servers_and_claude_state(self):
        self.write_json(".claude.json", {"appState": "fixture-private", "mcpServers": {
            "personal": {"command": "personal-server"},
        }})
        self.run_sync()
        path = self.agent / "mcps/mcp-servers.json"
        declaration = json.loads(path.read_text())
        del declaration["mcpServers"]["openalex"]
        path.write_text(json.dumps(declaration))
        self.run_sync()
        actual = json.loads((self.destination / ".claude.json").read_text())
        self.assertEqual(actual["appState"], "fixture-private")
        self.assertIn("personal", actual["mcpServers"])
        self.assertNotIn("openalex", actual["mcpServers"])

    def test_sync_retires_a_destination_this_platform_no_longer_manages(self):
        self.run_sync()
        manifest = json.loads(self.layout.manifest.read_text())
        self.assertIn(str(self.destination / ".agents/mcp.json"), manifest["managed_destinations"])
        retired_link = self.destination / ".config/retired-tool/config.toml"
        retired_link.parent.mkdir(parents=True)
        retired_link.symlink_to(self.agent / "tools.env")
        retired_file = self.destination / ".retired-tool/config.yml"
        retired_file.parent.mkdir(parents=True)
        retired_file.write_text("generated: true\n")
        unrelated = self.destination / ".retired-tool/user-owned.yml"
        unrelated.write_text("kept: true\n")
        manifest["managed_destinations"] = sorted(
            manifest["managed_destinations"] + [str(retired_link), str(retired_file)])
        self.layout.manifest.write_text(json.dumps(manifest))
        self.run_sync()
        self.assertFalse(retired_link.is_symlink())
        self.assertFalse(retired_file.exists())
        self.assertTrue(unrelated.is_file())
        self.assertEqual((self.agent / "tools.env").is_file(), True)
        current = json.loads(self.layout.manifest.read_text())["managed_destinations"]
        self.assertNotIn(str(retired_file), current)

    def test_sync_backs_up_retired_codex_config(self):
        config = self.destination / ".codex/config.toml"
        config.parent.mkdir(parents=True)
        config.write_text('model = "user-selected"\n')
        self.layout.local.mkdir(parents=True)
        self.layout.manifest.write_text(json.dumps({"managed_destinations": [str(config)]}))
        self.run_sync()
        self.assertFalse(config.exists())
        self.assertEqual((config.parent / "config.toml.before-agent-sync").read_text(),
                         'model = "user-selected"\n')

    def test_repeat_sync_is_byte_identical_and_does_not_modify_sources(self):
        before = {path.relative_to(self.agent): path.read_bytes()
                  for path in self.agent.rglob("*") if path.is_file()}
        self.run_sync()
        snapshot = {path: path.read_bytes() for path in self.destination.rglob("*")
                    if path.is_file() and not path.is_symlink()}
        self.run_sync()
        for path, expected in snapshot.items():
            self.assertEqual(path.read_bytes(), expected, str(path))
        for path, expected in before.items():
            self.assertEqual((self.agent / path).read_bytes(), expected, str(path))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(installed_issues(self.layout), [])

    def test_installed_check_detects_missing_links_and_edited_policy(self):
        self.run_sync()
        (self.destination / ".pi/agent/AGENTS.md").unlink()
        self.write_json(".pi/agent/settings.json", {"defaultModel": "wrong"})
        with redirect_stdout(io.StringIO()):
            issues = installed_issues(self.layout)
        self.assertTrue(any("link missing" in issue for issue in issues))
        self.assertTrue(any("pi: installed values differ" in issue for issue in issues))

    def test_removed_optional_static_links_are_retired(self):
        templates = self.destination / ".claude/templates"
        agents = self.destination / ".pi/agent/agents"
        templates.parent.mkdir(parents=True)
        agents.parent.mkdir(parents=True)
        templates.symlink_to(self.agent / "claude/templates")
        agents.symlink_to(self.agent / "pi/agents")
        self.run_sync()
        self.assertFalse(templates.exists() or templates.is_symlink())
        self.assertFalse(agents.exists() or agents.is_symlink())

    def test_global_map_cannot_leak_dotfiles_project_rules(self):
        self.destination.mkdir(exist_ok=True)
        home_map = self.destination / "AGENTS.md"
        home_map.symlink_to(self.agent / "AGENTS.md")
        self.run_sync()
        self.assertFalse(home_map.is_symlink())
        project_map = self.agent.parent / "AGENTS.md"
        self.assertEqual(project_map.readlink(), Path("agent/AGENTS.md"))

    def test_claude_import_reaches_the_global_policy_from_the_real_file(self):
        self.run_sync()
        # Claude Code resolves the import beside the link's target, so follow it independently here.
        real = (self.destination / ".claude/CLAUDE.md").resolve()
        imported = real.parent / real.read_text().strip().removeprefix("@")
        self.assertEqual(imported.read_text(), (self.agent / "policy/global.md").read_text())
        self.assertFalse((self.destination / ".claude/AGENTS.md").is_symlink())
        # The form that silently loaded nothing must fail source validation and the installed check.
        (self.agent / "claude/CLAUDE.md").write_text("@AGENTS.md\n")
        with self.assertRaisesRegex(ValueError, "must import policy/global.md"):
            self.run_sync()
        with redirect_stdout(io.StringIO()):
            self.assertTrue(any("does not load the global policy" in x for x in installed_issues(self.layout)))

    def test_second_brain_hooks_render_to_claude_settings(self):
        self.run_sync()
        settings = json.loads((self.destination / ".claude/settings.json").read_text())
        rendered = {
            event: [(hook["command"], tuple(hook["args"]))
                    for group in groups for hook in group["hooks"] if "rex" not in hook["command"]]
            for event, groups in settings["hooks"].items()
        }
        expected = {
            event: [("/Users/idohaber/.local/bin/brain", ("hook", event))]
            for event in ("SessionStart", "UserPromptSubmit", "SessionEnd", "PreCompact")
        }
        self.assertEqual(rendered, expected)
        self.assertIn("fork", settings["hooks"]["SessionStart"][0]["matcher"].split("|"))

    def test_rex_session_hook_survives_sync(self):
        self.run_sync()
        settings = json.loads((self.destination / ".claude/settings.json").read_text())
        commands = [hook["command"] for group in settings["hooks"]["SessionStart"] for hook in group["hooks"]]
        self.assertEqual(sum("rex __internal session-start --agent claude" in c for c in commands), 1)

    def test_validation_rejects_empty_skill_set_and_colliding_names(self):
        empty = self.root / "empty"
        empty.mkdir()
        with self.assertRaisesRegex(ValueError, "no skills"):
            skill_inventory([empty])
        with self.assertRaisesRegex(ValueError, "collision"):
            skill_inventory([self.agent / "skills", self.agent / "skills"])

    def test_invalid_yaml_is_rejected(self):
        path = self.agent / "skills/mcp-authoring/SKILL.md"
        path.write_text("---\nname: [invalid\ndescription: fixture\n---\n")
        import yaml
        with self.assertRaises(yaml.YAMLError):
            skill_inventory([self.agent / "skills"])

    def test_unsupported_mcp_fields_do_not_disappear_in_adapters(self):
        with self.assertRaisesRegex(ValueError, "unsupported portable shape"):
            check_mcp({"mcpServers": {"demo": {"url": "https://example.invalid"}}})
        with self.assertRaisesRegex(ValueError, "unsupported portable shape"):
            check_mcp({"mcpServers": {"demo": {"command": "demo", "headers": {"x": "y"}}}})
        with self.assertRaisesRegex(ValueError, "non-empty"):
            check_mcp({"mcpServers": {}})


if __name__ == "__main__":
    unittest.main()
