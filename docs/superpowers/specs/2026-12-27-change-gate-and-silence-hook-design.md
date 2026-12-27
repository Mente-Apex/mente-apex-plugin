# The change-gate and the silence hook — design

**Status: BUILT on the branch, pending Boris's review.** Written by Claude on
2026-12-27 at Boris's request to look at what the plugin should contribute to a
spec-first workflow. §3.1 and §3.2 are implemented, each in its own commit so
either can be dropped. The answers taken for §4 are defaults chosen to be easy to
reverse, not rulings; §6 records them. The `bin/` move (§4.5) is not built.

Continues [`2026-07-30-quality-in-the-loop-design.md`](2026-07-30-quality-in-the-loop-design.md)
(the frequency ladder, §2) and
[`2026-08-02-cycle-gate-verdict-design.md`](2026-08-02-cycle-gate-verdict-design.md)
(the verdict ruling). Sections of those are written **"ladder §2"** and
**"verdict §4"**; a bare "§3" means this document.

---

## 1. Where the ladder stands

| Tier | When | Status on 2026-12-27 |
|---|---|---|
| Write-time | per edit | exists, advisory prose |
| Cycle-gate | per green cycle | **built as a reporter**: `complexity_probe.py --gate`, called from `/tdd`'s REFACTOR step |
| Change-gate | per branch | **still missing as a thing you can run** — its parts exist |
| Audit | on demand | exists: the seven-lens umbrella |

Two gaps remain, and they are different in kind.

**1.1 The cycle-gate cannot block.** Verdict §2 ruled that silence is the only
thing that blocks. The CLI then could not implement the blocking half, for the
reason its own docstring gives: a self-contained invocation cannot observe that it
was never invoked. So today the rule is enforced by the sentence in
`skills/tdd/SKILL.md` that asks for it — the exact arrangement ladder §1.2 called
"a guard needing a nag".

**1.2 The change-gate has no entry point.** Its ingredients all ship:
`complexity_probe.py --scope merge-base`, `mutation_gate.py --scope merge-base`,
the `clean-code` quick review, the import-cycle check inside `clean-architecture`.
Nothing runs them together over a branch and returns one answer. A build that came
in through `/tdd` therefore goes from the last green cycle straight to `/ship`,
and the next quality signal is an audit someone has to remember to ask for.

There is a third gap the ladder never listed, visible only from a spec-first flow:
**nothing checks the diff against the spec.** Every lens asks "is this code good";
none asks "is this what was asked for". `/tdd`'s spec intake (v1.7.0) now ends with
a criterion → test trace, which is the builder's own claim. A claim by the session
that wrote the code is not a check.

## 2. What changed outside the plugin

The harness can now do the thing verdict §2 needed and the CLI could not. A
Claude Code `Stop` hook runs when the agent tries to end its turn; exit code 2
sends it back to work with stderr as the reason. The hook receives the session's
transcript path, so it *can* observe silence: "production files were edited this
turn, and the probe was never run".

This is the distinction Anthropic's current guidance draws between an instruction
the model reads and one the harness enforces — a rule with zero exceptions belongs
in a hook, because a line in a skill is still the model's call. "Produce a
measurement or say why there isn't one" is a rule with zero exceptions by
construction: the escape hatch (`unverified`, with a reason) is inside the rule.
Blocking on it can never be wrong, which is verdict §2's own argument for why it
is safe.

## 3. Proposal

### 3.1 The silence hook (closes §1.1)

A `Stop` hook, `hooks/cycle_gate_silence.py`, through the launcher like
`merged_branch.py`.

- **Blocks when** the turn edited at least one file the probe has a backend for,
  and the transcript shows neither a probe run nor a stated reason for its absence
  after the last such edit.
- **Passes** on everything else: no edits, edits only to files with no probe
  backend, a probe run of any status (`ran`, `degraded`, `unverified`), or an
  explicit one-line reason.
- **Never rules on the numbers.** It checks that the check ran. Ladder §3.1 and
  verdict §2 survive untouched.
- **Scoped to agent-written code under `/tdd`,** per verdict §2's scope split. The
  cheapest honest signal is the working branch: `tdd/*`, or a lens's own prefix.
  On any other branch the hook is silent.
- **Fails open.** A hook that cannot read the transcript, or crashes, exits 0 with a
  line on stderr. A broken guard that blocks every stop would be removed within the
  hour, and then there is no guard.
- The harness already caps consecutive blocks, so a hook that is wrong cannot hold
  a session hostage.

Risk to check before building: the transcript format is the harness's, not ours.
The hook must degrade to `unverified` — pass, and say so — on a shape it does not
recognise, and its tests must pin that.

### 3.2 `/change-gate` (closes §1.2)

A thin, user-invoked skill: one command over `merge-base..HEAD` that runs what
already exists and prints one report in the status vocabulary.

| Check | Engine | Cost | When unavailable |
|---|---|---|---|
| Complexity of changed functions | `complexity_probe.py --scope merge-base --json` | seconds | `unverified` + reason |
| Mutation on the diff | `mutation_gate.py --scope merge-base` | ~1 min, opt-out with `--no-mutation` | `unverified` + reason |
| Import cycles introduced | the graph tool `clean-architecture` already uses | seconds | `degraded`, named rung |
| Line craft of the diff | `clean-code` quick gear | one read | — |
| **Spec conformance** | a fresh subagent given the diff and the spec, nothing else | one subagent | `unverified: no spec named` |

Rules it inherits rather than restates: the gate reports and never blocks on
content; absence is data; it writes no code. (The draft also said `/ship` would show its
output in the PR body. `/ship` does not read it.)

The spec-conformance row is the only new analysis. Its brief is three questions —
what the spec asked for that the diff lacks, what the diff does that the spec did
not ask for, what looks implemented but wrong — each finding quoting the spec line.
It runs in a context that has not seen the build session, because a reviewer that
watched the code being written reviews its own reasoning.

### 3.3 What this does not do

- It does not move any lens earlier. Ladder §2's ruling stands: an anemic model or
  a god class has no answer until code exists at scale.
- It does not itself add a planning or interview skill; `/tdd`'s spec intake is the seam
  into whatever wrote the spec. As drafted this said the plugin would have no other. That
  no longer holds: `/work`, built on the same branch, clarifies and writes a spec (§7).
- It does not ship thresholds (verdict §4.2).

## 4. Open questions — Boris's calls

1. **The carve against `engineer`.** Ladder §6 notes `engineer:refine` and
   `engineer:arch-check` already sit at the change-gate tier, wired to a charter.
   I have not seen that plugin. Either `/change-gate` lives there and calls these
   engines, or it lives here and `engineer` calls it. Building it here without that
   answer creates the duplication ladder §6 warned about.
2. **Is the silence hook on by default?** A plugin hook runs in every session where
   the plugin is enabled. Scoping by branch prefix (§3.1) keeps it quiet outside
   plugin-driven work, but "installing this plugin can stop my turn" is a property
   the operator should choose. Default-on with an env switch, or opt-in.
3. **Does spec conformance belong in this plugin at all?** It is the one check here
   that is not a code-quality sensor. The alternative is to leave it to the
   built-in `/code-review` with a spec-aware prompt, and keep the gate purely
   mechanical.
4. **Mutation in the default run.** A minute per branch is cheap for a human-paced
   flow and expensive for an agent looping on it. Default-on with `--no-mutation`,
   or the reverse.
5. **`bin/` and claude.ai.** Unrelated to the gate but found in the same pass:
   `claude plugin validate` reports that claude.ai and Cowork refuse a plugin with a
   top-level `bin/`. Moving `bin/mente-python` is mechanical here, but
   `tests/test_hook_wiring.py` shows other plugins (`${MEM}/bin/mente-python`)
   follow the same layout, so it is a convention change across repos, not a rename.

## 5. If approved, the order

1. The silence hook, test-first, behind whatever default §4.2 settles. Smallest,
   independent, and it turns an existing ruling from prose into mechanism.
2. `/change-gate` with the four mechanical rows.
3. The spec-conformance row, if §4.3 says yes.

## 6. What was built, and the defaults taken

| Section | Built as | Default taken for §4 | To reverse it |
|---|---|---|---|
| §3.1 | `hooks/cycle_gate_silence.py`, declared under `Stop` in `hooks/hooks.json` | **On**, on `tdd/*` branches only, blocks a stop at most once, `MENTE_APEX_CYCLE_GATE_HOOK=off` disables it | delete the `Stop` entry |
| §3.2 | `skills/change-gate/`, user-invoked only | Lives **here**; mutation **on** with `--no-mutation`; spec conformance **included**, and only when a spec is named | delete the skill directory |

Why here and not in `engineer` (§4.1): every engine the gate calls ships in this
plugin, so placing the gate beside them keeps it runnable with this plugin alone
and leaves `engineer` free to call it. This was decided without sight of
`engineer`. If `engineer:refine` already is this gate, the skill here should go
and its conformance brief should move there.

Three things differ from §3.1 as drafted. The first two were found while building,
the third in the first live run:

- **A "stated reason" is any assistant text after the last edit that mentions the
  probe.** The draft said "an explicit one-line reason" without saying how a
  script would know one. Matching on the word keeps the hook to its remit: it
  detects silence and does not grade the answer.
- **The block is a JSON decision on stdout with exit 0, not exit 2.** Claude Code
  treats a Stop hook's exit 2 as non-blocking when stderr resembles a missing
  script. It also writes the transcript asynchronously, so the hook reads the
  final message from its input rather than from the file.
- **An edit is not only an Edit call.** The first live run wrote all its code with
  `sed` and heredocs, which the hook could not see. When a turn has no file-writing
  tool call but did run the shell, the hook now asks git for files changed or
  committed whose modification time falls inside the turn. Git gives no position, so
  a probe run or mention anywhere in the turn answers. Not covered: shell edits in a
  turn that also used Edit or Write, or that dispatched a subagent.

An independent review then narrowed it. Rejected edits, files outside the repository
and commits that a rebase only replayed no longer count; it waits while background work
is in flight; running the probe means running it, not naming the file; and the command
it gives names the changed files, since neither probe scope covers both committed and
uncommitted work. §2's "blocking on it can never be wrong" holds only for edits made
with a file-writing tool. On the git path a file the operator saves, or restores from a
stash, during the turn is counted as well.

Live status: in headless `/work` runs on `tdd/*` branches the hook let the stops
through, since the probe had been run. In a separate headless session that committed a
file through the shell and said nothing about the probe, it blocked once, the agent
gave its reason, and the next stop went through.

**§4.5 stays a proposal.** Moving the launcher out of `bin/` touches about forty
call sites and the guards in `tests/test_launcher.py` and
`tests/test_skill_integrity.py`, and `tests/test_hook_wiring.py` shows the same
`bin/mente-python` layout in at least one other repository whose hooks are
registered through config-sync. What it would buy is unproven: the plugin needs a
shell, git and Python 3.14, and whether claude.ai or Cowork can run it at all once
they accept it has not been tested. A convention change across repositories for
an unmeasured gain is the operator's call.

## 7. `/work`, recorded after it was built

`/work` was not part of this proposal and had no design record of its own. This is it.

**What it is.** One command that carries a request to the point where the operator types
`/ship`: open the run, size, clarify, spec, approval, build, check, hand over. It writes no
production code; each stage is a skill or script that ships elsewhere in the plugin.

**Where its parts come from**

| Source | What was taken |
|---|---|
| Anthropic, "Building effective agents" | Routing by size, so small work skips the ceremony; stages chained with a gate between them; a bounded loop between builder and evaluator |
| Matt Pocock's skills | Clarifying one question at a time, each with a recommended answer; the spec as the hand-off to the build; the look back that ends a run (`## Learned`) |
| Superpowers | State in files rather than in the conversation; a fresh reviewer that did not see the build |
| This plugin | `/tdd` and its spec intake, the complexity probe, the conformance brief, the git convention, `/ship` |

**Decisions the review of PR 166 forced**

- **The run owns a branch from its first file,** with the request and base commit in the
  log. Before, nothing written ahead of the build could be moved to another machine.
- **Code is committed before it is checked.** The reviewer and the probe read commits, and
  the probe reports `ran` over an empty range. `/tdd` therefore has a rule for `/work`:
  checkpoint each green cycle, make no commit offer.
- **A run can end "not ready".** It stays resumable, and the operator is not told to ship.
- **One run, one branch.** A new run on another run's branch is a question.
- **A bug with a known cause is a behaviour to add.** One with an unknown cause goes to
  the debug skill.

**What it does not do.** It runs neither `/change-gate` nor `/code-review`; its check is
the conformance reviewer, the proof command and the probe. Large work is not sliced.

**Seen working,** in headless sessions on the dummy repository: small work end to end; a
normal run that stopped at the draft spec, ignoring an approval given before there was one;
two second sessions that took the approval and finished without asking again, one of them
started from `main`; a reviewer finding sent back, fixed and re-checked; a second request
refused on an unshipped run's branch; and a failing proof command ending in "not ready".

**Untested:** a person answering the questions one at a time; a real second machine; an
interrupted build; large work; stacks other than Python; the eval set. In headless runs the
size message of stage 1 is still not printed before the work starts, only in the log and
the summary.
