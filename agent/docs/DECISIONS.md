# Decision log

This append-only log records why the current rules in `agent/docs/ARCHITECTURE.md` exist. The
architecture contract says what is true now; later entries supersede earlier ones without deleting them.

## 2026-09-04 — shared agent platform

- 2026-09-04 — **Herdr remains the session substrate** — it already exposes persistent named
  workspaces, panes, agent lifecycle state, and worktree operations for all three installed harnesses —
  returning to tmux rejected because it would discard the agent-aware control surface.
- 2026-09-04 — **FirstMate is integrated upstream, not reimplemented** — its durable supervision,
  restart recovery, worktree lifecycle, and delivery modes exceed a thin captain skill — vendoring or
  immediately building a local clone rejected because either creates a second orchestration codebase.
- 2026-09-04 — **GNHF and no-mistakes remain distinct execution modes** — unattended iteration and
  delivery validation have different failure and authority boundaries — one universal autonomous
  pipeline rejected because it would make routine interactive work inherit unattended mutation policy.
- 2026-09-04 — **Stable policy is separated from mutable harness state** — the live Claude, Codex, and
  Pi processes have already written project context, trust hashes, onboarding state, and UI preferences
  through tracked symlinks — whole-file symlinks rejected where the destination self-mutates.
- 2026-09-04 — **The agentic-rules playbook remains external and authoritative** — it already owns the
  shared testing, documentation, CI, architecture, and release procedures — copying those skills into
  dotfiles rejected because duplicate skills drift and can load twice.
- **Superseded 2026-09-04 by the Herdr-only entry below.**
  2026-09-04 — **`agentctl start` is the normal entry point** — it creates or reuses one FirstMate
  workspace, starts Pi by default, and attaches Herdr — a remembered sequence of Herdr and harness
  commands rejected because it recreates the tab-juggling the platform is intended to remove.
- 2026-09-04 — **Chat stays terse and explanation moves to Lavish** — concise outcomes remain readable
  in a terminal while rich local HTML supports diagrams and anchored feedback — long prose in every
  harness rejected because it is difficult to scan, compare, and annotate.
- 2026-09-04 — **Optional questions are suppressed, authority questions are not** — established defaults
  and narrow pre-approved commands remove routine interruptions — disabling all safety prompts rejected
  because it would grant destructive and external authority without a bounded decision.
  **Amended 2026-09-04** for Codex runtime permissions by the explicit YOLO request below.
- 2026-09-04 — **`agentctl start` enters Herdr and nothing else** — the operator expects the entry point
  to expose the multiplexer before choosing a harness — implicitly launching Pi/FirstMate superseded
  because it hid the workspace interface behind one model's TUI; proved by `agent/tests/run.sh`.
- 2026-09-04 — **Treehouse owns every agent worktree while Herdr owns terminal visibility** — one pooled,
  lease-aware lifecycle keeps concurrent work isolated and lets native `treehouse enter <name>` provide
  fast navigation — Herdr creation, harness-native worktrees, GNHF's worktree flag, and raw Git worktree
  allocation rejected because multiple owners can recycle, reset, or orphan another owner's work.

## 2026-09-04 — coherence audit: configuration ownership (§§1, 2, 3, 8)

- **Global policy and the dotfiles map have separate scopes** — the root map cited a missing path,
  and the home link injected project commands into unrelated repositories; relative project links and
  Claude imports replace that accidental second global source. Evidence: authored scope fixtures in
  `agent/tests/test_config.py`; original coherence intent R2.
- **Canonical configuration wins and unowned runtime state survives** — the prior JSON overlay won
  conflicts while Codex preserved only a narrow list of tables. One parsed renderer handles both
  ownership directions and rejects unsupported MCP fields. The fixture suite reads output independently
  and proves repeated-sync byte equality, stale-entry retirement and duplicate-link cleanup.
- **Python 3.11+, PyYAML and tomli-w are explicit script dependencies** — observed macOS Python 3.9
  failed TOML checks, while unavailable YAML silently skipped validation. The floor comes from the
  standard-library TOML API; exact parser pins live only in `agent/requirements.txt`.
- **Installed checks are part of doctor and adopted pins have one owner** — the old doctor passed with
  stale links and duplicated version constants. `--check-installed` and `agent/tools.env` replace those
  false greens; floating MCP/plugin dependencies remain explicitly reported.
- **GNHF uses a reviewed execution mode and the source revision** — the installed upstream default
  bypasses Codex sandboxing, and Treehouse allocates from its own base. Preflight validates the runner
  config and a clean source; same-repository and fast-forward checks pin the starting revision.
  Authored CLI fixtures cover failure codes, dirty input and unsupported adapters. The iteration default
  remains ten (existing behavior); usage-limit waiting defaults to zero (chosen to bound unattended waits).
- **Superseded 2026-09-05 by the idosleep memory-owner entry below.**
  **Project memory cannot leave its declared root** — absolute, relative and symlink escapes were
  possible through `--file`. Resolved containment and source-field secret checks were pinned by temporary
  fixtures until the local memory router was removed. Native run logs stay with their original owner.

## 2026-09-04 — coherence audit: procedure owners and CI (§§4, 8, 9)

- **Skills retain one procedure owner** — git-collaboration duplicated commit/release formats and
  attribution, write-skill forced primary-checkout writes and Claude metadata, and orchestrator assumed
  one Agent tool and context model. The local skills now route to the engineering playbook and current
  provider capabilities. Prior plans are explicitly historical; all Pi research roles retain global
  policy even when project context is omitted. Intent: coherence R3.
- **The local gate is the CI gate** — there was no hosted workflow for the platform. One read-only
  workflow invokes the existing scripts; a fast guard self-tests its rejected cases before checking
  each commit against the contract-owned frozen list. A missing Git base cannot masquerade as success.
  Intent: coherence R4. Branch-protection administration remains outside this dotfiles change.
- **CI checks Python 3.11 and 3.14** — the floor is the TOML-reader requirement and 3.14 is the measured
  development interpreter. Local source checks take under one second and the fixture suite under five;
  chosen job caps are three/five minutes to allow hosted setup while bounding hangs. Checkout v4 and
  setup-python v5 action SHAs were resolved from their upstream Git refs on 2026-09-04.


## 2026-09-04 — one skill source and explicit Git owners (§§3–4, 6, 8)

GNHF found two Claude plugin skills diverged from the local playbook, which contains pre-existing
uncommitted work. Native plugin updates cannot reproduce those edits. All harnesses now use per-skill
links to the same sources, with real discovery roots and the duplicate Claude plugin disabled.
This removes snapshot reconciliation as a required operating step and preserves the external work.
Provider plugins still supply capabilities when they do not duplicate shared doctrine.

General manuscript review now derives facts from each project's protocol and evidence. Telemetry
triage resolves repositories/releases once and consumes project-owned queries/workflows. Shared skill
authoring, MCP and Herdr edits stay in the assigned checkout; activation follows landing. Task templates
route decisions/testing/memory instead of maintaining parallel conventions.

The shell publisher and Pi stash checkpoint extension are retired: they added implicit Git owners,
and stash apply never proved exact restoration. Docker checks now claim environment/syntax smoke
only, preserve command failures and mount source read-only without the host socket. The retired work
installer test returns an explicit error. Tests use fake failing commands, not a real Docker daemon.

Sync preflights all mutable JSON/TOML/YAML destinations before writing, so malformed late inputs do not
partially activate policy. Writes are individually atomic; filesystem failure across files is not a
transaction. Regression fixtures cover shared skill targets, disabled duplicate policy, missing
playbook, malformed live state, memory routes and upstream command/argv boundaries.

The guard and workflow are frozen interfaces too (§7); changing enforcement requires its rationale
in the same commit. CI resolves the merge base for a PR whose target advanced. Doctor treats absent
optional runners as unavailable features and failed installed version probes as failures.


## 2026-09-04 — coherence audit gates verified (§6)

The retained resolution summary closes the five audit-intent gates with command evidence and reconciles
all 15 GNHF findings. The broader operational gate stays open
for fleet/session/delivery and representative model-activation trials. The report keeps GNHF's exact
end status, test scope, provider limits and concurrent-work preservation explicit.

## 2026-09-04 — Pi discovery uses native RPC (§§6–8)

The installed Pi 0.85.0 public SDK and its resource-loader module both fail to import because they
transitively require the absent experimental @earendil-works/pi-server package. The native bundled CLI
works. The diagnostic now uses get_commands over offline RPC with no session, prompt, tools or TUI,
instead of relying on SDK implementation imports or installing an unrelated server dependency.

The probe has a 30-second timeout and validates the correlated response, nonempty skills, unique names
and source paths. It explicitly does not prove context-file loading or every extension diagnostic.
Authored fake CLI responses exercise empty success, upstream failure and a valid skill identity.
The real Pi CLI returned 38 skills, including all 33 shared skills and five package-owned skills.


The shared MCP declaration now pins the packages already installed in the local npx cache:
@upstash/context7-mcp 4.0.5, openalex-research-mcp 0.5.0 and @playwright/mcp 0.0.80.
This prevents @latest or omitted versions changing the next session's server implementation.
The source JSON remains the sole pin owner and all adapters consume it. These are top-level version
pins, not a fully locked transitive dependency graph or evidence of remote service health.


Native Pi discovery also exposed three automatically loaded guides from pi-subagents and
pi-interactive-shell. The former prescribes a supervisor posture for substantial tasks; the latter
recommends its native worktree flag. Shared orchestrator/Treehouse policy owns those decisions.
The documented Pi package object filter disables those packages' skill resources while retaining
their extensions. Provider mechanics remain available from installed help/source on demand.
The two remaining package skills (intercom and MCP scripting) describe transport/tool mechanics.

## 2026-09-04 — Codex uses explicit YOLO defaults (§3.7)

**Superseded 2026-09-04** for the sandbox mode by the workspace-write correction below.

- 2026-09-04 — **New Codex sessions use never/full-access and automatic tool overrides** — the user
  explicitly requested no permission prompts, supplying the decision absent from the earlier rationale
  "it would grant destructive and external authority without a bounded decision". Canonical settings
  replace forced MCP prompts and survive sync; an alias or editing only the generated file would miss
  other launch paths or be overwritten. Intent: original user Codex-permissions request.
  Verification uses `agent/tests/run.sh`, source/installed configuration checks, and Codex's resolved
  configuration. Restart verification uses native conversation IDs and Herdr state; active work must
  reach a safe boundary before reload. Managed requirements and other harnesses are outside this change.

## 2026-09-04 — Codex retains the workspace sandbox without approval prompts (§3.7)

**Superseded 2026-09-19** by the explicit full-access default below.

- 2026-09-04 — **Codex uses `approval_policy = "never"` and `sandbox_mode = "workspace-write"`** —
  the user supplied these exact values after the YOLO request. Full filesystem access is superseded;
  commands outside the sandbox fail rather than requesting escalation. Canonical and generated TOML
  agree after sync, and `sync-agent-config.sh --check-installed` verifies persistence. Intent:
  the original user Codex-workspace request.

## 2026-09-04 — FirstMate uses token-aware crew dispatch (§2.3, §3.8, §5.1, §6, §7.11)

- 2026-09-04 — **FirstMate worker spawns use a dotfiles-seeded size-aware dispatch profile** — the
  user gave standing permission to spend cheaper low-effort Luna/mini profiles on small bounded tasks
  and stronger high-effort profiles on large or ambiguous work. A single static worker model was rejected
  because it either wastes tokens on mechanical tasks or underpowers hard work; an untracked hand edit was
  rejected because `doctor` could not prove it remained active; silent intelligence downgrades remain
  rejected by FirstMate's own standing-permission rule, so this tracked profile is the permission source.
  Intent: original user FirstMate-dispatch request. Verification: `agent/tests/run.sh`,
  `agent/tests/test_cli.py::ExecutionTests.test_fleet_launch_writes_firstmate_dispatch_config`, and
  `agentctl doctor` drift reporting.

## 2026-11-17 — the Codex adapter is removed; Claude Code and Pi remain (§§2, 3.5–3.7, 3.10)

- 2026-11-17 — **The platform supports two harnesses, Claude Code and Pi** — the ChatGPT account began rejecting the configured Codex model (`gpt-6-astra`) and Pi's default (`gpt-5.5`), which failed the no-mistakes review step and blocked delivery; Ido chose to drop the ChatGPT-specific tooling rather than chase its model names. `agent/codex/`, its generated `~/.codex` policy link, config, rules and MCP rendering, the Codex orchestration default in `policy/global.md`, and the never-installed SketchyBar Codex item are removed; §3.7 and §3.10 are retired in place. Pi keeps its `openai-codex` provider because it is the only one signed in, with the default model moved to `gpt-5.6-terra`, which the account still serves — switching Pi's provider is a separate sign-in. Keeping Codex with a pinned working model rejected: it preserves a third adapter nobody launches. Evidence: `agent/tests/run.sh`, `agentctl doctor`, `pi -p --model gpt-5.6-terra` answering.

## 2026-11-07 — ~/SecondBrain replaces idosleep as the memory owner (§§1, 4, 8)

- 2026-11-07 — **`~/SecondBrain` and its `brain` CLI own agent memory; idosleep is retired** — idosleep's live store stopped consolidating at scale and recall failed near 49k traces. The replacement is a markdown vault (Karpathy LLM-wiki layout) with four Claude hooks (SessionStart, UserPromptSubmit, PreCompact, SessionEnd) and a sleep pass. `claude/settings.json` now carries the `brain` hooks; the idosleep hooks, MCP server and cron lines are removed. Its vault `~/.idosleep` is kept read-only. Evidence: `brain status`, `grep -c idosleep claude/settings.json` = 0.

## 2026-09-05 — idosleep owns agent memory (§§1, 4, 8) — superseded 2026-11-07

- 2026-09-05 — **`idosleep` is the sole agent-memory owner** — the installed CLI already exposes
  automatic hook capture/injection plus `recall`, `sleep`, MCP tools and manual `idosleep remember`, while
  the dotfiles `scripts/remember` CLI and `skills/remember` maintained a second routing policy and second
  set of stores. Keeping both was rejected because agents would split facts across two dedupe, secret
  screening and retrieval systems; evidence: `idosleep --help`, `idosleep remember --help`, and
  `tests.test_config.OwnershipTests.test_memory_policy_has_no_local_router_overlap`.
- 2026-09-05 — **Global instructions move from `agent/memory/global.md` to `agent/policy/global.md`** —
  the file is policy loaded by every harness, not a memory substrate. Removing the `memory/` source path
  prevents it being confused with idosleep's vault while preserving the same shared instruction scope;
  deleting global policy outright was rejected because Codex, Pi and Claude still need one portable policy
  source separate from the dotfiles project map.
- 2026-09-05 — **The dotfiles adapter keeps only active local skills, prompts and retained summaries** —
  the detailed 2026-09-04 intent/audit files, Claude track template, custom Pi subagent roles, and several
  personal workflow skills were intentionally removed by the maintainer. Synchronization now treats
  `claude/templates` and `pi/agents` as optional adapter directories and retires old generated symlinks
  when their sources are absent; tests assert the optional-link behavior instead of restoring deleted
  content.

## 2026-09-05 — Herdr refresh and AXI helper workflow (§§2, 3, 5, 8)

- 2026-09-05 — **Pi-backed FirstMate refreshes Herdr's Pi bridge before launch** — Herdr updates can change the Pi agent-status integration, and a stale bridge makes Herdr lose Pi lifecycle state. `agentctl fleet --harness pi` and `install-agent-tools.sh` now run `herdr integration install pi` and check status before Pi starts; the fast troubleshooting path records `/trust`, restart, and missing-tool recovery.
- 2026-09-05 — **Adopt only workflow-matched AXI helpers** — `axi.md` recommends agent-ergonomic CLI wrappers with token-efficient output and contextual next steps. This platform adopts `gh-axi` for GitHub operations, `chrome-devtools-axi` for browser exploration, `lavish-axi` for local review artifacts, and `quota-axi` for local quota visibility. Broad cloud/database/package AXIs remain project-local choices, `cyber-mux` is rejected because Herdr owns terminal multiplexing, and memory AXIs are rejected because `idosleep` owns memory.

## 2026-09-05 — default delivery is worktree, no-mistakes PR and guarded green merge (§§2, 3, 5–7)

- 2026-09-05 — **Known projects default to FirstMate `no-mistakes +yolo`** — the user granted standing merge authority for work that has passed the proper testing/no-mistakes review pipeline. Encoding that posture in `agent/projects.json` and rendering it into FirstMate's private `data/projects.md` was chosen over hand-editing FirstMate state because `agentctl doctor` can report drift and future project additions inherit the same default. The `+yolo` authority is bounded to green, in-scope PRs; red, destructive, irreversible, security-sensitive, and out-of-scope work still escalates.
- 2026-09-05 — **Dotfiles opts into no-mistakes for delivery to `main`** — adding root `.no-mistakes.yaml` gives this repository a reviewed lint/test baseline (`agent/tests/run.sh` plus shell syntax) instead of relying on an ad hoc local merge. `agentctl ship` now drives the no-mistakes AXI PR path from a clean feature branch and uses `gh-axi pr merge --auto` for guarded GitHub auto-merge scheduling. Directly fast-forwarding `main` from the feature branch was rejected because it bypasses PR review, CI evidence, and branch protection.

## 2026-09-05 — Retire FirstMate, Herdr, GNHF and Treehouse; adopt PHILOSOPHY.md (§§2, 3, 5–8)

- 2026-09-05 — **The platform drops the fleet supervisor, session multiplexer, unattended-loop runner and
  worktree pool** — four upstream tools each owned part of a session, checkout or merge lifecycle, so no
  single process could be named as the owner of a branch, and each one had to be pinned, installed,
  documented and dry-run tested to stay honest. Keeping them behind flags was rejected because an unused
  command still has to be tested and kept true, and its stale prose is trusted by the next agent; keeping
  only the worktree pool was rejected because agents that allocate a second checkout split ownership of
  the branch, its commits and its cleanup between processes that cannot see each other. The worktree
  policy is now: agents work in the checkout they were launched in and do not create worktrees, with the
  existing `git worktree add` and harness-native worktree denials retained as the mechanical guard.
  Verification: `agent/tests/run.sh`, `agent/scripts/sync-agent-config.sh --check`,
  `agent/scripts/agentctl doctor`, and a repository-wide grep for the retired tool names.
- 2026-09-05 — **The operator surface is `agentctl doctor | sync | ship`** — `start`, `project`, `fleet`
  and `overnight` existed only to launch the retired tools. Exit codes are unchanged. Frozen-list items 6,
  11 and 12 are marked retired in place rather than renumbered, because §7 numbers are cited from commits,
  tests and the coherence guard, and renumbering breaks those citations silently.
- 2026-09-05 — **`agent/docs/PHILOSOPHY.md` states the mechanism-selection rule once** — skills teach,
  CLIs act, MCP exposes, and each rule names the failure it prevents. It replaces the reasoning that was
  spread across the retired tools' prose; putting it in AGENTS.md was rejected because the map has a line
  budget and philosophy is read once, not every session.
- 2026-09-05 — **`agent/MULTI-HARNESS-PLAN.md` is deleted** — it was already marked a historical design
  record superseded by this contract, and its Herdr-created-worktree recommendations directly contradicted
  the worktree policy above. A superseded plan left in the tree is read as instruction by the next agent.

## 2026-09-19 — Codex delegates execution and defaults to full access (§§3.7, 3.10)

- 2026-09-19 — **Codex defaults to `approval_policy = "never"` and
  `sandbox_mode = "danger-full-access"`** — the user explicitly requested persistent YOLO defaults,
  superseding the 2026-09-04 workspace-sandbox choice. Keeping workspace-write would continue denying
  authorized filesystem changes. Canonical configuration and sync own this choice; invocation overrides
  and managed requirements remain effective.
- 2026-09-19 — **The primary Codex agent quantifies assignments and delegates execution by default** —
  bounded native workers keep the user-facing coordinator available for new assignments. A global
  instruction was chosen over an optional skill so the default loads every session; an external fleet
  supervisor was rejected because native delegation already supplies the needed capability. Explicit
  direct-execution requests override the default per assignment. Intent and verification are consolidated in
  [ARCHITECTURE.md §§3.7, 3.10 and 6](ARCHITECTURE.md) (reference relocated 2026-09-20).


## 2026-09-20 — Requirements live in canonical documents (§4.5)

- 2026-09-20 — **Update the existing contract, decision log, philosophy and manuals instead of adding
  dated requirements files** — the shared architecture-contract skill required a new dated file for
  each ask, creating a second record that drifted from canonical project docs. Global policy and the
  canonical agentic-rules procedures now route changes to existing documents; new Markdown requires
  a distinct necessary purpose or an explicit user request. The dated Codex-defaults file is removed
  after consolidating its behavior in §§3.7/3.10 and its acceptance criteria in §6. This supersedes its
  separate intent-record location, not the 2026-09-19 defaults or their rationale.

## 2026-09-20 — Ponytail skills use shared discovery (§3.6)

- 2026-09-20 — **Vendor Ponytail 4.10.0 as six shared Markdown skills** — the user requested
  installation for every agent. The reviewed upstream snapshot and MIT license live under
  `agent/skills/`, and existing sync links expose it to Claude Code, Codex and Pi. Plugin hooks,
  auto-updates and extra runtimes are unnecessary for skill discovery; the pinned source is recorded
  in `agent/skills/README.md`. User and repository instructions retain precedence.

## 2026-09-21 — Tiered Claude Code subagents ship from dotfiles (§3.2)

- 2026-09-21 — **Author research, build and refactor subagents once under `agent/agents/` in Opus and
  Sonnet tiers** — the user asked for handoff-ready agents at two cost tiers, limited to Opus and Sonnet.
  Sync links each file into `~/.claude/agents` and validates frontmatter, so the roster cannot drift from
  the checkout or silently gain a Haiku or Fable tier. Only Claude Code reads this directory; Codex and Pi
  keep their own delegation adapters.

## 2026-10-11 — Tools own the skills that describe them (§3.6)

- 2026-10-11 — **Retire `agent/skills/idofig` and `agent/skills/suna`; idofig and SUNA install their own
  pointer skills** — the user asked that each package carry its skill. Both copies here had drifted:
  the `suna` file had opted out of the app's managed updates while the app shipped newer steps, and
  the `idofig` file described APIs a project pinned to an older idofig does not have. idofig now ships
  `docs/agents.md` (the former skill body) in its wheel, `idofig docs` locates it for the installed
  version, and `idofig skill install` writes a pointer skill that refuses links and files it did not
  write; the SUNA app heals its marked pointer skills, now `suna` and `suna-presentations` (moved
  into SUNA's `resources/skills/` and updated to its current deck verbs).

## 2026-10-30 — Skill pass: track Ponytail upstream, retire overlapping skills (§3.6)

- 2026-10-30 — **Ponytail is a tracked upstream skill package, not a vendored snapshot** — the pinned
  4.10.0 copy had fallen behind upstream 5.3.3, and the user asked for it to stay current on its own.
  `agent/skill-packages.json` declares the repository; the opt-in installer clones or fast-forwards it
  and prints incoming commits, sync stays offline and links its `skills/`, and doctor reports the
  revision as floating. This supersedes the 2026-09-20 vendoring and its two local help/gain edits.
- 2026-10-30 — **Retire `manuscript-review` and `code-quality`** — manuscript work moved to SUNA, so a
  second docx-based review route would drift (the `docx-tools` CLI stays as the Word reader because
  SUNA only exports DOCX). `code-quality` repeated rules owned by `ponytail`, `security-review`,
  `testing-backend` and `python-production`; its language-agnostic remainder moved into
  `engineering-discipline`, and subagent profiles preload that instead.

## 2026-11-18 — preserve the retired Codex config and capture Claude forks (§§1, 3)

- 2026-11-18 — **SecondBrain receives every Claude session-start shape** — a fork begins a session as
  much as startup, resume, clear, or compact, and omitting it leaves the memory owner unaware of a
  live branch. The SessionStart matcher now includes `fork`; a separate fork-only memory route was
  rejected because `brain` owns all capture. Evidence: `agent/tests/test_config.py`.
- 2026-11-18 — **Sync preserves a real retired Codex config before removing its managed destination** —
  a selected model is user state, not a reason to retain the Codex adapter. A unique
  `config.toml.before-agent-sync*` backup prevents the adapter retirement from deleting it; preserving
  and rendering the Codex policy was rejected because only Claude Code and Pi remain supported.
  Evidence: `agent/tests/test_config.py`.

## 2026-11-18 — provision declared parsers for the local delivery test (§6)

- 2026-11-18 — **The dotfiles delivery test creates its project-local parser environment when absent** —
  a fresh checkout may have a Python 3.11+ interpreter but not PyYAML or tomli-w, so the test runner
  cannot validate the canonical configuration. `.no-mistakes.yaml` creates `agent/.venv` and installs
  the pinned requirements before `agent/tests/run.sh`, whose interpreter selector prefers that venv.
  Requiring the caller to install global parsers was rejected because a clean delivery test must run from
  its declared project dependencies. Evidence: `.no-mistakes.yaml` test command and
  `agent/tests/run.sh`.


## 2026-12-21 — Load the global policy in Claude, colour paste-ready drafts (§§1, 3)

- 2026-12-21 — **Claude's global instructions import `../policy/global.md`** — `@AGENTS.md` resolved beside
  the real `agent/claude/CLAUDE.md`, where no such file exists, so Claude Code silently ran without the
  global policy. Captured request bodies showed the old form missing and a relative import from the real
  file loading. The unused `~/.claude/AGENTS.md` link is retired. Evidence: `agent/tests/test_config.py`.
- 2026-12-21 — **Paste-ready text uses a `draft` fence drawn by a Claude Code mod** — the user copies
  drafts into mail, and a blockquote's bar gets in the way. `agent/claude/mods/draft-block` draws the
  block in colour with a copy button. Restyling every `text` fence was rejected: those also hold output.
- 2026-12-21 — **Rex's session hook is canonical** — sync owns `SessionStart`, so the hook that
  `rex skill setup` writes was removed by the next sync.
- 2026-12-21 — **Skill packages name the skills they link** — four of six Ponytail skills were unused
  and still cost discovery context. `skill-packages.json` entries become `{repo, skills}`.
- 2026-12-21 — **Retire context7, update Playwright MCP to 0.0.88, add the Rex community MCP** — context7
  had no recorded calls in 60 days and web search covers its role. The canonical model becomes `opus`,
  matching the live choice.

## 2027-01-02 — Search the academic library before the web (§3)

- 2027-01-02 — **Paper lookups start in `~/homelab/academic_library`** — an agent reported a paper as
  unreadable behind a publisher's block while its PDF was in the library: `librarian find` went straight to
  the web, and nothing outside that skill named the library. The rule is in the global policy, because most
  paper questions never load the skill. It adds a file-name search by author because Spotlight misses some
  PDFs by both title and DOI. Wrapping the OpenAlex MCP server to search the library was rejected:
  Spotlight already indexes the PDFs' full text.

## 2027-01-02 — One index for the academic library (§3)

- 2027-01-02 — **`library.bib` at the library root indexes every file; folder indexes are generated** — only
  the temporal-interference folder had a `.bib`, so about 490 of 743 files were in no index and `sort` filed
  papers elsewhere without recording them. One BibTeX file suits citation tools and plain search, and a
  few hundred entries need no database. An index per folder was rejected: a paper's folder is a guess the
  searcher must make first, and copies drift. `TI.bib` stays, generated, because TI-vector-review reads it.
- 2027-01-02 — **One entry per citable version, keyed by DOI** — manuscripts and supplements sit under their
  paper, while a preprint keeps its own entry and a link, because it is cited by its own DOI. Matching by
  title had given 18 preprints the published paper's DOI, so `intake.py` refuses that.
- 2027-01-02 — **`intake.py find` replaces the two searches in the policy above** — it reads the index, file
  names and Spotlight in one call, so the papers Spotlight misses are found without a second step.
