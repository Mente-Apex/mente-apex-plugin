# mente-apex

Private Claude Code plugin — Mente Apex business utilities **and** Claude config sync across machines.

## Skills

### Business

| Skill | Command | What it does |
|-------|---------|-------------|
| menteapex-onboarding | `/menteapex-onboarding` | Create HubSpot contact/company/deal + local Customers/ folder + registry entry |
| menteapex-deliverable | `/menteapex-deliverable` | Render any client-facing deliverable (offer, proposal, agreement, licence, DPA, handover, update brief, pre-production notice) to on-brand HTML/PDF from the Legal/ Markdown source, in EN/es-ES/es-419/hr, then draft the client email |
| menteapex-invoice | `/menteapex-invoice` | Generate branded invoice or service contract HTML/PDF |

### Dev workflow

| Skill | Command | What it does |
|-------|---------|-------------|
| **work** | `/work <what you want>` | **The one command for a piece of work.** Sizes the request, clarifies it with you, writes a short spec for your approval, builds it through `/tdd`, has an independent reviewer check the result against the spec, and stops for you to type `/ship`, or says it is not ready and what is open. Works on its own `tdd/<slug>` branch and keeps its state there in `docs/work/<slug>/`, so a run can resume. Version 1 runs small and normal work; slicing large work into tickets is not built yet |
| ship | `/ship` | Branch (if on main) → commit (Conventional Commits) → push → open PR in one pass. Typing it is the go-ahead: it shows its plan and carries on, and stops only for a missing remote, an unknown base branch or a file that looks like a secret |
| release | `/release` | Cut and publish a version: gate → stamp → build → tag → publish → verify-install. Build adapters (`python/uv`, `python/uv-nobuild`, plus `typescript/npm`, `java/maven`, `java/gradle` and `rust/cargo` stubs) and distribution adapters (`distributions/claude-plugin`, plus `distributions/npm-registry`, `distributions/maven-central`, `distributions/crates-io` and `distributions/oci-image` stubs) supply the commands on two independent axes; the core names neither, so a new target or a new shipping shape is a new file. Refuses a dirty tree, a red gate, a second hardcoded version literal, or an artifact that does not match the declared pattern. Exactly one confirmation, immediately before anything leaves the machine |
| **code-quality** | `/code-quality [path]` | **Umbrella full audit** — runs all seven review lenses (clean-architecture, ddd-analyze, solid, gof, clean-code, test-quality, acceptance-quality) in one parallel pass and merges them into a single deduplicated Critical/Major/Minor report (a smell two lenses both see is filed once, at the right altitude), then hands that report to the same human decision-gate and TDD apply engine each lens uses. Scopes and baselines the tree once instead of seven times. Each lens still runs standalone |
| clean-code | `/clean-code` | Clean-code standard for the repo — ranked principles (with the places they should bend) that guide Claude when writing code here, and drive read-only reviews with `file:line` + severity when checking a diff or PR |
| solid | `/solid [path]` | SOLID analysis & guided refactor: analyzer drafts findings → independent reviewer verifies and writes a tiered refactor plan (Critical/Major/Minor) → after human sign-off, an implementer applies recs one at a time with the full test suite run after each change |
| tdd | `/tdd` | Test-driven development: strict red-green-refactor (one test at a time) with a requirements interview up front, or built straight from a written spec or ticket (`/tdd #142`, `/tdd SPEC.md`) with every acceptance criterion traced to a test; feature + legacy-code modes (characterization pins before touching untested code), Python/pytest and TypeScript/Vitest (Jest-compatible) adapters, refactor handoffs to `/clean-code` and `/solid`. Other skills can invoke it programmatically to get code built test-first. Bugs are out of scope (they belong to a debug skill) |
| change-gate | `/change-gate [spec] [--no-mutation]` | One quality read of the current branch before it ships: complexity of the changed functions, mutation testing on the diff, import cycles, a quick clean-code read and, when a spec or ticket is named, an independent check of the diff against it. One report; reports and never blocks; changes no file |
| gof | `/gof [path]` | Gang of Four pattern analysis & guided refactor: analyzer detects + grades existing patterns (A–F) and proposes where unimplemented patterns genuinely help → independent reviewer verifies, tiers (Critical/Major/Minor) and cross-references `/solid` → after sign-off, approved changes are applied through the TDD refactor engine, suite green after each. Produces a Markdown report + self-contained HTML preview in `gof-reports/` |
| clean-architecture | `/clean-architecture [path]` | Clean Architecture component/dependency audit: analyzer checks the Dependency Rule and component principles (ADP/SDP/SAP, REP/CCP/CRP) → independent reviewer verifies and tiers findings (Critical/Major/Minor) → after sign-off, approved changes are applied through the TDD refactor engine, suite green after each. Audit-first (no build mode); degrades gracefully without a graph tool (`grimp`/`import-linter` for Python, `dependency-cruiser`/`madge` for TS) |
| ddd | `/ddd` | Domain-Driven Design in two modes. **Design**: model a new domain (ubiquitous language, bounded contexts, aggregates), gate it for sign-off, then drive `/tdd` to build it innermost-out. **Analyze**: review existing code through a DDD lens (anemic model, logic stranded in controllers or ORM models, missing ports) into a tiered report plus a reverse-engineered `docs/domain` proposal — report-only |
| test-quality | `/test-quality [path]` | Test-suite audit: structure, craft, mocking strategy and stale-test tending. A test nominated for deletion has to be proven dead (coverage non-regression plus the mutation gate) before it goes |
| acceptance-quality | `/acceptance-quality [path]` | Acceptance-suite audit — the Gherkin/acceptance layer a human actually reads: spec-as-spec, implementation leakage, domain coverage, step-definition duplication, prose consistency. Audit-only; auto-skips when the repo has no such suite |

> **Convention for code-modifying skills** ([docs/git-convention.md](docs/git-convention.md)):
> a `<skill>/<slug>` working branch is opened before the first edit, and at the end the
> skill *offers* — never auto-runs — a commit + PR (typically by handing off to `/ship`).
> `/solid`, `/gof`, and `/clean-architecture` apply their changes through `/tdd`'s programmatic refactor job and cross-reference each other via `docs/lens-overlap.md`.
> `/code-quality` is the umbrella that runs all seven lenses at once and consolidates their reports; each remains individually invokable.

> `/ship` and `/release` are complementary and never overlap: `/ship` owns commit → push →
> open PR and never touches a version; `/release` owns the version, the tag, and everything
> outward-facing, and never opens or merges a PR. Both resolve the remote and default
> branch through [docs/git-remote-resolution.md](docs/git-remote-resolution.md).

### Building from a spec

`/tdd` is the build step of a spec-first flow, whatever wrote the spec. Hand it a
ticket, a `SPEC.md` or a plan task and it skips the interview, shows how it read the
document before the first test, builds what the document asks for and nothing else,
and ends with a criterion → test trace
([skills/tdd/references/spec-intake.md](skills/tdd/references/spec-intake.md)):

```
clarify and write the spec   your choice of tool, or /ddd design mode for a real domain
/tdd <ticket or spec>        working branch → red-green-refactor → complexity probe per cycle
/code-review                 correctness of the diff (built into Claude Code)
/change-gate SPEC.md         one report on the branch, including diff against spec
/ship                        commit → push → PR; typing it is the go-ahead
```

The lenses stay where they were: an audit you run on demand, not a step in every build.

### One command for the whole flow

`/work <what you want>` takes a request from clarifying to the point where you type `/ship`.
For normal work it asks its clarifying questions one at a time, then stops twice: for you to
approve the spec, and for you to ship. Small work skips the questions and the spec.

It does not run every step above. Its own check is a fresh reviewer comparing the diff with
the spec (normal work only), the command that proves the repository green, and the complexity
probe over the branch. `/code-review` and `/change-gate` stay optional extras you can run
before `/ship`; `/change-gate` is the fuller one, adding mutation testing, import cycles and a
clean-code read. It learns each repository on its first run there and
writes what it found to `docs/work/profile.md` (stack, the command that proves the work is
green, where the glossary and decisions live, extra checks, house rules), which you edit to
change how it behaves in that repository.

**On another machine.** Install the plugin there the same way (see Installation, or let
`/config-sync` carry your plugin list). A run opens its branch before it writes anything and
commits its request, answers, spec and log there as it goes. Push that branch from the first
machine, check it out on the second, and `/work` picks up from `docs/work/<slug>/log.md`. Work
that was not committed when you stopped, at most the cycle in progress, stays behind. This has
been tried across sessions, not yet across machines.

### Config sync

Keeps your Claude **config files** (CLAUDE.md, rules, skills, agents, the `memory/`
files, settings.json) in sync across machines via a private Git repo, with a structured
section-aware merge when machines diverge (optional LLM merge via
`CONFIG_SYNC_LLM_MERGE=1`). Engine: `scripts/config_sync.py`.

| Skill | Command | What it does |
|-------|---------|-------------|
| config-sync-setup | `/config-sync-setup` | First time, or connecting a new machine to your config-sync repo |
| config-sync | `/config-sync` | Push/pull/merge config across machines (run whenever you switch); `/config-sync status` for a read-only view of machines, shared artifacts, and sync history |

> **Two different systems, don't confuse them.** *Config sync* (above) moves your
> `~/.claude` config files between machines. **Mente Apex memory** — the `mem` CLI and
> the `mente-apex-memory` MCP server — is the knowledge brain that captures and recalls
> facts and has its own `mem sync`. Config sync is not the brain.

## Hooks

**SessionStart — merged-branch detector.** After a PR is merged in the forge UI, the plugin
injects up to three lines of context so the agent knows without being told: that the current branch
has landed, how far the local default branch has fallen behind, and which merged branches
are still sitting in `refs/heads`. It runs one single-branch `git fetch` and is silent on a
clean repo, a non-repo directory, a detached HEAD, or an unmerged branch. Squash- and
rebase-merges rewrite commits and are invisible to the local ancestor check.

**Stop — cycle-gate silence check.** On a `tdd/*` working branch, when a turn edited source
files and is about to end without the complexity probe having run and without a word about
why, the agent is sent back once to run it or to say why there is no output. Files written
through the shell count too: git is asked what changed since the turn began. It never reads
the numbers: a probe run of any status passes, and so does one sentence about the probe. Git
cannot say who changed a file, so one you save in your editor while the agent is using the
shell counts too. It is silent on every other branch and while background work is running,
never blocks the same stop twice, and lets the stop through on anything it cannot read. Set `MENTE_APEX_CYCLE_GATE_HOOK=off` to disable it.

## Installation

```bash
claude plugin marketplace add Mente-Apex/mente-apex-plugin
claude plugin install mente-apex
```

On Claude Code 2.1.275 or later the same thing is one step, from inside a session:

```
/plugin install mente-apex --marketplace Mente-Apex/mente-apex-plugin
```

> **Claude Code only, for now.** claude.ai and Cowork refuse any plugin that ships a
> top-level `bin/` directory, and this one keeps its interpreter launcher at
> `bin/mente-python`. `claude plugin validate .` reports it on every run.

> **Fresh-machine bootstrap.** Config sync propagates your `~/.claude` *content*, but
> the plugin's own skills and `config_sync.py` engine are **not** part of a snapshot —
> they live in the plugin cache. On a new machine you must install the plugin (either form
> above) **before** `/config-sync-setup`, otherwise there is nothing to run the sync.

First-time config-sync setup (creates the `~/.claude/config-sync-repo` sync repo against
a private Git remote you control):

```
/config-sync-setup
```

> Upgrading from the old `open-memory` naming? The first run of `/config-sync-setup` or
> `/config-sync` auto-migrates your legacy `~/.claude/open-memory-*` paths to
> `config-sync-*` (idempotent — a no-op once migrated).

## What config sync does and doesn't touch

| Item | Synced |
|---|---|
| CLAUDE.md, rules/, skills/, agents/, memory/ | ✓ |
| settings.json | ✓ (env vars and API keys stripped) |
| OAuth tokens / API keys | ✗ Never |
| .claude.json | ✗ Never |

**Note:** Skill/agent **deletions** now propagate — a retired skill on one machine is proposed for removal on the others (consent-gated); snapshot config remains union-only. To remove **config content** (a memory, rule, or CLAUDE.md section) across the network you must delete it on every machine and from the consolidated snapshot. See `/config-sync` for details.

## Requirements

- `HUBSPOT_API_KEY` env var for automated HubSpot record creation (optional — falls back to manual instructions)
- Business skills resolve paths from `$BUSINESS_ROOT` (default `$HOME/Documents/Business`);
  `/menteapex-deliverable` reads the live brand from `$BRAND_ROOT` (default
  `$BUSINESS_ROOT/Brand`, holding `tokens/tokens.css`), falling back to vendored brand
  assets beside the skill if the source is unreachable. Override either to run on another machine.
- `git` + [`uv`](https://docs.astral.sh/uv/) for the config-sync skills, plus a private Git repository to hold your config
- `uv` for everything Python this plugin runs on your machine — the config-sync engine, the
  deliverable renderer, and the hooks. All of it goes through `bin/mente-python`,
  never the `python3` your OS ships (3.9 on current macOS, which cannot parse modules written
  at 3.14). That launcher prefers uv, falls back to a system interpreter new enough to run
  this code — telling you to install uv when it does — and, when nothing on the machine
  qualifies, says so instead of failing with a `SyntaxError`. No pip installs: standard
  library only.
- **Pin an interpreter.** Nothing here hardcodes a version — uv uses the pin you choose: a
  repo's own `.python-version` first, then the global one. Set the global one once:

  ```bash
  uv python pin --global 3.14.6   # writes ~/.config/uv/.python-version
  ```

  Without a pin uv picks whatever it can find, which differs per machine; the config-sync
  skills say so when they notice none. Pin at or above 3.14 — that is what the shipped
  modules are written for, and a repo pinned lower will fail to run them.

## Development

The environment is managed by [uv](https://docs.astral.sh/uv/); `uv.lock` is
committed so every machine resolves identical versions. Never activate `.venv`
by hand — `uv run` does it for you.

```sh
uv sync                  # build the environment from pyproject.toml + uv.lock
uv run pytest            # run the test suite
uv run black .           # format (black owns all formatting)
uv run ruff check --fix . # lint, autofixing what it can
```

Both formatter and linter must be clean before a commit. Runtime code stays
standard-library-only — `pytest`, `black`, and `ruff` are declared under
`[dependency-groups] dev` and never ship to users of the plugin.

### Complexity probe

Measures changed functions so the cleanup step produces evidence instead of
prose. Three entry points, one engine:

```bash
# during a TDD cycle — appends the cycle-gate verdict after the measurement
sh "$CLAUDE_PLUGIN_ROOT/bin/mente-python" "$CLAUDE_PLUGIN_ROOT/scripts/complexity_probe.py" --scope working-tree --gate

# reviewing a chunk you wrote by hand — never blocks
sh "$CLAUDE_PLUGIN_ROOT/bin/mente-python" "$CLAUDE_PLUGIN_ROOT/scripts/complexity_probe.py" --sink review OrderService.java:40-120

# feeding an audit
sh "$CLAUDE_PLUGIN_ROOT/bin/mente-python" "$CLAUDE_PLUGIN_ROOT/scripts/complexity_probe.py" --scope full --json
```

The rule: **produce a measurement, or state why there isn't one. Silence is the
only thing that blocks.** Numbers are triage — a high count is a place to look,
never a finding on its own.

`--gate` reports that verdict, it does not enforce it by exit code: this CLI
always produces a measurement (a real one, or an `unverified` one carrying the
reason it couldn't run), so the only thing the rule ever calls "silence" — an
agent never running the probe at all — is not something a self-contained
invocation of this script can observe about itself. In transcript/review mode
`--gate` appends the verdict line after the measurement; with `--json` it adds
a `verdict` object (`status`, `message`) inside the same payload so stdout
stays one parseable document.

Every run states what it measured — the scope's own description of the target,
so `File.py:3-4` selecting no function is distinguishable from a file that has
none. A range names one function, so it must name a file: `some/dir:1-2` is
refused as `unverified` rather than answered by applying lines 1-2 to every
file under the tree.

A target *you* name that cannot mean anything is refused the same way, because
a typo must not read like a clean file. That covers a path that isn't there —
bare, ranged, or one of several — the `--repo-root` the scope words resolve
through, and a range beginning past its file's last line. Two things are
deliberately not refused: a path list git returns, since a deleted file
legitimately appears in a diff, and a range that merely overhangs the end,
since "from here down" selects real lines.

Thresholds come from what your repo already declares (Checkstyle, PMD, ruff's
`mccabe`, ESLint's `complexity`). The plugin ships none of its own. A config it
finds but cannot read is reported as absence *with the cause* — on stderr, and
as `thresholds.diagnostics` in the JSON payload — because "this repo declares
no limit" and "your declared limit has a typo in it and is being ignored" are
different facts. Statuses follow
[`docs/status-vocabulary.md`](docs/status-vocabulary.md).
