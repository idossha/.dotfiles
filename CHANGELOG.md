# Changelog

Notable changes to the dotfiles are recorded here using the
[Keep a Changelog](https://keepachangelog.com/en/2.0.0/) format.

## [Unreleased]

### Removed

- **The context7 MCP server and four unused Ponytail skills are gone** — `ponytail` and `ponytail-review` stay.
- **Codex is no longer a supported harness** — `agentctl sync` stops generating `~/.codex` policy,
  configuration and rules, and `agentctl doctor` no longer probes for it. Claude Code and Pi are
  unchanged. The next sync removes the generated `~/.codex/AGENTS.md` link and backs up
  `~/.codex/config.toml` before removing it; only local settings captured by the last sync are kept in
  the ignored `agent/local/codex-config.local.toml`.
  `~/.codex/rules/default.rules` and the rest of `~/.codex` are left in place for the user to delete.
- **The tmux `ido` shell function is gone** — use `rexup` for the same editor, agent and shell layout.
- **idosleep no longer captures or recalls agent memory** — its hooks are replaced by `brain`; the old
  vault at `~/.idosleep` is left in place, read-only.
- **The fleet supervisor, session multiplexer, unattended-loop runner and pooled worktree provider are
  gone** — the platform no longer installs, configures or launches them, and `agentctl start`, `project`,
  `fleet` and `overnight` are removed with them. Agents now work in the checkout they were launched in and
  do not create worktrees. Delivery is unchanged for projects that opted in: those carrying
  `.no-mistakes.yaml` still ship through `agentctl ship`, and every other project uses ordinary pull
  requests. Nothing red is pushed or merged. Existing checkouts keep their history; if a pooled worktree
  is still on disk, land or discard its work and remove it by hand.

### Added

- **`/librarian sort` files the paper inbox in one go** — it names, moves and indexes new PDFs, and trashes
  duplicates it recognises by content, so an annotated copy is matched and its notes are kept.
- **One command finds any paper in the library** — `intake.py find` searches the new `library.bib` index, file
  names and full text, and lists preprint and published versions together. `audit` reports files the index
  misses, and `link` joins two versions. `sort` now indexes every paper, whatever its folder.
- **Email drafts appear in colour with a copy button** — Claude Code draws `draft` blocks without the
  vertical bar, so they paste cleanly. Restart Claude Code after `agentctl sync`.
- **Rex key bindings are tracked** — `rex/.config/rex/init.lua` installs with the other stow packages.
- **Rex pane resizing repeats** — after `ctrl+a` and `shift+h/j/k/l`, keep pressing `shift+h/j/k/l` to resize
  further; `enter` or `escape` returns to typing.
- **Rex can match the Ghostty look** — `bin/rex-appearance` applies the Carbonfox theme, font size, padding,
  Option as Alt and a toolbar that shows on hover to a running Rex for Mac. It also saves window
  transparency, which needs a Rex restart and was still solid in dark mode on Rex 1.0.1.
- **Claude Code shows pasted images inline in Rex** — `.zshrc` turns its image thumbnails on there; other
  terminals keep their own detection. Open a new shell to pick it up.
- **`rexup` opens a Rex session per project** — `rexup` builds every registered project, `rexup NAME` or
  `rexup DIR` builds one, and `rexup --here` adds an agent and shell around the current pane, plus a
  lazygit tab in git repositories; it leaves starting the editor to the user. Existing sessions are left alone.
- **Agents can show a figure beside the conversation in Rex** — the `rex-view` skill draws SVG, PDF and
  image files in a side pane and redraws them when the file changes.
- **Agent memory lives in `~/SecondBrain`** — sessions are captured and recalled by the `brain` hooks;
  `brain note` keeps something on purpose and `brain search` looks it up.

- **A short statement of how the agents are meant to work** — `agent/docs/PHILOSOPHY.md` records the
  rule for choosing between a skill, a CLI and an MCP server, and the failure each platform rule prevents.

### Changed

- **Agents look for a paper in the academic library before OpenAlex or the web** — papers you already own
  are no longer reported as paywalled. Run `agentctl sync` to pick it up.

### Fixed

- **Claude Code follows the global agent policy again** — its import pointed at a missing file and failed
  silently; `agentctl doctor` now reports that.
- **Claude Code knows its Rex pane** — the Rex session hook survives `agentctl sync`.
- **Pi starts again on the ChatGPT account** — its default model is now `gpt-5.6-terra`; the previous
  default was rejected by the account, which also failed the delivery gate's review step.
- **SketchyBar no longer sources a missing Codex item** — the bar configuration and its smoke tests
  referenced `items/codex.sh`, which was never installed.

- **MCP server versions remain stable between sessions** — all three shared servers use exact versions
  of the locally installed packages.
- **Pi discovery survives an SDK packaging failure** — the offline probe now uses native RPC, with
  explicit limits on what command/skill discovery proves.
- **The engineering playbook is identical across local harnesses** — Claude now links to the same
  skill sources as Codex and Pi; its duplicate cached agentic-rules plugin is disabled.
- **Shared review skills no longer impose another project's results** — manuscript review derives
  facts from project evidence, and telemetry triage resolves current repositories/releases once.

- **Shared policy remains authoritative across harnesses** — synchronization preserves local runtime
  state while correcting duplicate skill discovery and Claude user MCP scope. Run `agentctl sync`,
  then `agentctl doctor`; Python 3.11+ and the pinned `agent/requirements.txt` parsers are required.
- **Overnight audits start from the requested revision** — bounded GNHF runs validate their execution
  mode, retain their Treehouse lease, reject dirty sources and report upstream failures consistently.
- **Project memory stays inside its project** — escaping `--file` paths and secret-looking source
  fields are rejected.

### Added

- **Agent platform CI runs the local gate** on Python 3.11 and 3.14, with self-tested source and
  per-commit contract guards. Provider activation and live delivery remain separate checks.

- **One command surface now operates the shared agent platform.** `agentctl` can switch named Herdr
  projects, launch FirstMate on Herdr, start bounded GNHF worktree runs, and enter project-approved
  no-mistakes delivery gates. Existing Claude Code, Codex, Pi, Neovim, and direct Herdr workflows remain
  available; adopted upstream tools are pinned and remain independently updateable.
- **The agent platform is available from every zsh directory.** The canonical shell path exposes
  `agentctl`; `agentctl start` opens Herdr directly, while FirstMate/Pi remains the explicit
  `agentctl fleet --harness pi` operation.
- **Codex plan usage is visible in SketchyBar.** The new Codex item reads authenticated usage through
  `quota-axi`, caches it locally, and exposes session and weekly windows in its popup. Existing
  SketchyBar items remain unchanged; without usage data the item shows an unavailable marker.

### Changed

- **FirstMate spends worker tokens by task size** — `agentctl fleet` and the tool installer now seed a
  crew-dispatch profile that routes small bounded tasks to low-effort Luna/mini agents and reserves
  stronger high-effort Codex profiles for large or ambiguous work. Existing Herdr, Treehouse, and
  FirstMate supervision boundaries remain unchanged.
- **Git has one explicit workflow owner** — the legacy shell GitHub publisher and Pi's misleading
  stash-restore extension are retired. Git collaboration routes commit/release rules to agentic-rules.
- **Docker checks report their actual scope** — environment and installer syntax only, with upstream
  failures preserved. The old work installer test is retired; it no longer swallows failures.

- **Launching an agent no longer writes runtime state into tracked policy.** Claude Code, Codex, and Pi
  now receive generated effective settings whose mutable values remain in local overlays. Shared
  AGENTS.md, skill, memory, MCP, testing, and development doctrine continues to be authored once under
  `agent/` or the external agentic-rules playbook.
- **Agent replies now default to a terse synopsis.** Explanations that benefit from diagrams,
  comparisons, plans, or dense review surfaces move to local Lavish artifacts; safety and authority
  prompts remain visible even while optional clarification is minimized.
