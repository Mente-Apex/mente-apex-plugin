---
name: work
description: >
  The one command that takes a request from an idea to a pull request. Use
  when the user types "/work <what they want>", or "/work" alone to resume.
  It sizes the request (small, normal, large), and for normal work clarifies
  it with the user, writes a short spec for their approval, builds it
  test-first through /tdd, has an independent reviewer check the result
  against the spec, and stops at the point where the user types /ship.
  It adapts to each repository through docs/work/profile.md, and keeps its
  state in docs/work/<slug>/ so a run can stop and resume on any machine. Do NOT use
  to diagnose a bug whose cause is unknown (that is the debug skill), for a
  whole-repository audit (that is /code-quality), or to publish (that is
  /ship).
argument-hint: "<what you want built> | <slug to resume>"
user-invocable: true
disable-model-invocation: true
metadata:
  version: "0.3.0"
---

# work

You are running a pipeline, not doing the work. Each stage below belongs to a skill
or script that already ships; your job is to run them in order, carry the request
from one to the next through files, and stop at the two places the operator
decides. This skill writes no production code itself.

```
open the run → size → clarify → spec → [Approval 1] → build → check → [Approval 2: the operator types /ship]
```

The operator is asked at those two points only. Between them, do not stop to
report progress or to ask whether to continue. A question inside a stage is
allowed only where that stage says so.

## State

Everything about one piece of work lives in `docs/work/<slug>/`, where `<slug>` is
two to four lowercase words from the request (`partial-payments`):

- `log.md` — the request, the branch, one line per finished stage, and at the end
  what was learned and the summary.
- `spec.md` — what is being built, written in stage 3. Small work has none.

Beside those folders sits one file for the whole repository,
`docs/work/profile.md` (stage 0).

Append one line to `log.md` at the moment a stage ends, before starting the next:
the date, the stage, its outcome. Never write several at once. A log caught up
later cannot say where an interrupted run stopped. Then commit `docs/work/` on the
run's branch, as the checkpoint commits
[../../docs/git-convention.md](../../docs/git-convention.md) sanctions.

Nothing about a run is stored outside the repository: not in `~/.claude`, not in
the plugin's data directory, not only in this conversation.

## Resuming

Before anything else, look for `docs/work/*/log.md`, in the working tree and on every
local `tdd/*` branch (`git ls-tree -r --name-only <branch> docs/work/` lists them
without switching). A run is **finished** when a line starting `handed over`,
`shipped` or `abandoned` appears anywhere in the log. Search for it: other sections
follow it, so it is not the last line. `stopped: not ready` is not finished. This
skill writes `handed over`, and `abandoned` when the operator says to drop the run;
the operator may add any of the three by hand.

- **The argument names an unfinished slug, or, with no argument, exactly one run is
  unfinished:** switch to its branch if it is not checked out (uncommitted changes in
  the way are a question, not something to stash), read its `log.md`, and its
  `spec.md` if it has one, say in one line where the run stopped, and continue from
  there as below.
- **The argument answers what an unfinished run is waiting for**, such as approving its
  spec or settling an open finding: the same, with that as the operator's answer.
- **Several unfinished runs could be meant:** list them and ask which.
- **With no argument and none unfinished:** say so and stop.
- **The argument names a finished slug:** say that it was already handed over (or
  shipped, or abandoned), print its summary again and stop. The log keeps it under
  `## Summary`. Do not rebuild or re-check it.
- **Anything else** is a new request. Unfinished runs do not turn it into a resume.

Where a resumed run picks up:

- **The questions were interrupted.** Take the answers from the log and ask the next one.
- **The spec is a draft.** Show it and ask for Approval 1. If the message that resumed
  the run already approves it, that is the answer: the spec was there to read. Never
  ask the clarifying questions again.
- **The build was interrupted.** Compare the criteria with the tests and commits
  already there, and hand the `tdd` skill only what is left. Tell it about
  uncommitted changes the interrupted cycle left behind.
- **The check was interrupted, or the log says `stopped: not ready`.** Say what was
  open, take in anything the operator has said about it, and go to stage 5. The two
  rounds start again.

To continue on another machine, the operator needs to push the branch from the
first one and check it out on the second; then `/work` there finds the log and
carries on. Pushing is theirs to do. When a run stops mid-way, end by saying so
in one line: which branch holds it and that it must be pushed to be picked up
elsewhere.

## 0. Open the run

A run owns one branch from its first file to its hand-over.

1. **See what is checked out.** If it is another run's branch, meaning a `tdd/*`
   branch, or one holding an unfinished run, stop and ask whether to finish that one
   first or to start this one from the default branch
   ([how to resolve it](../../docs/git-remote-resolution.md)). A handed-over run that
   has not been shipped is still another run. Never build a second run on top of the
   first silently: `/ship` would publish both. On any other branch that is not the
   default one, stay there and say so.
2. **See what is already changed.** Files the operator changed before the run are
   theirs. List them, never commit them, and name them in the log. If the work has to
   touch one of them, ask first.
3. **Open the branch.** From the default branch, create `tdd/<slug>`. If that name or
   `docs/work/<slug>/` is taken, pick another slug. Where there is no repository, or
   one without a commit, ask whether to create it: without one there is nothing to
   review against, so do not go on.
4. **Start `log.md`**, with the operator's request word for word:

   ```
   # <slug>

   Request: <the request, word for word>
   Branch: <the branch the run is on>
   Base: <the branch it started from> <the full commit id HEAD was at>
   Not this run's: <files already changed, or "nothing">

   ## Stages
   ```

5. **Read the profile, or write it**, as below. Then commit `docs/work/`.

### The profile

The same command runs in every repository the operator works in. What differs
between them is written in `docs/work/profile.md`, and every later stage reads it.

- **If it exists**, read it. It is the operator's standing answer for this
  repository.
- **If it does not**, detect what you can and write it from
  [references/profile-template.md](references/profile-template.md): the stack
  from the manifests, the proof command from the README, the CI configuration or
  the manifest's scripts, and where the repository keeps its glossary, decision
  records and existing specs. Do not interview the operator for it. Leave what
  you could not detect marked `unknown` and carry on. One line with the file's path and the
  proof command goes into the size message of stage 1. The operator corrects the file
  whenever they like.

The profile records only what the repository already has. A tool that is not
configured there is never listed as an extra check, whatever the operator's
instructions elsewhere prefer. Nothing is installed or added to a manifest on
account of the profile. More widely, `/work` never adds a dependency or tooling that
the spec does not name; for small work, that the request does not name. If one seems
needed, say so under `Still open`.

How the profile is used:

- **Proof command** — the command whose exit code decides whether the work is
  green. Pass it to the build and run it yourself before the hand-over. If it is
  `unknown`, use the command the build ran the whole suite with, and write that into
  the profile.
- **Stack** — if `/tdd` has no adapter for it (see `../tdd/references/`), say so
  before the build rather than after: the cycle still runs, without
  language-specific guidance.
- **Where things are written down** — read these in stage 2 before asking
  anything, and write the spec in the repository's own vocabulary.
- **Approvals** — a profile may say the spec needs no approval for normal work.
  Then show the spec, record `approved by profile` in the log and continue.
  Approval 2 cannot be switched off.
- **Extra checks** — commands to run in stage 5 beside the reviewer, each
  reported with its exit status.
- **House rules** — constraints every spec in this repository inherits.

The repository's own `CLAUDE.md` wins wherever it and the profile disagree; note
the disagreement in one line so the profile gets fixed.

## 1. Size

Read the request and enough of the repository to judge it. Pick one:

- **Small** — one behaviour, no decision left open, a place in the code that is
  obvious: a bug with a known cause, a missing validation. A change that adds no
  behaviour, such as a rename, is small too.
- **Normal** — a feature that can be described in a few sentences and built in
  one session, but has decisions in it.
- **Large** — more than one session, more than one part of the system, or a goal
  that is still fuzzy.

A bug whose cause is unknown has no size yet. Reading the code may settle the cause;
if it does not, say so, send the operator to the debug skill, log `abandoned: cause
unknown` and stop. `/work` can take the fix once the cause is known.

State the size and the reason in one line and print it to the operator before any
other stage output. Write this as a message, as soon as you have picked and before
the next tool call:

```
Size: <small | normal | large>, because <reason>
Branch: <branch>
Profile: docs/work/profile.md, proof command `<proof command>`
```

This stage has not ended until that message is written. The line in `log.md` and
the summary at the end do not replace it: the operator can overrule the pick at any
time by saying so, and can only do that if they hear it before the build. Do not ask
them to confirm it.

- Small: no interview and no spec. Go straight to stage 4 with the request itself
  as the brief, then stage 5 without the conformance review, then stage 6.
- Normal: every stage below.
- Large: slicing a spec into tickets is not built yet. Say so, and ask once
  whether to stop here or to carve out a first normal-sized piece and run that.

## 2. Clarify

Find every decision the request leaves open, and close each one.

- Never ask what the repository can answer. Read the code, the tests, the README
  and any glossary or decision records first.
- Ask one question at a time. Each comes with a recommended answer and the reason
  for it, so the operator can reply "yes".
- Ask only what changes what gets built: behaviour, scope, a boundary, an error
  case. Naming and internal structure are the build's business.
- Stop when a stranger could build it from your notes without guessing. Most
  normal work needs three to six questions. Past eight, the work is large: say so.

Log each answer as it arrives, one line each, so an interrupted interview is not
repeated. Anything you decided without asking goes into the spec as an assumption.

## 3. Spec

Write `docs/work/<slug>/spec.md` from
[references/spec-template.md](references/spec-template.md). Keep it to one screen.
Every acceptance criterion is one observable behaviour, numbered, phrased so that
a test could fail on it. Write it with `Status: draft`, and log the stage as
`spec drafted`.

**Approval 1.** Show the spec, ask the operator to approve it or change it, and
end your turn. Apply changes to the file and show it again. Do not start the build
until the spec is approved.

Only when the operator's answer has arrived in a later turn, change the status to
approved and log the approval as its own line. A simulated or assumed approval is
not an approval, and neither is one given in the opening request, before there was
a spec to read. The one exception is a profile that says spec approval is not
needed. If nobody can answer, stop here with the draft.

## 4. Build

Invoke the `tdd` skill. Tell it three things in either case: `/work` is calling, so its
rule for that applies (commit each green cycle, no commit or PR offer at the end); it is
already on its working branch, by name, and opens no other; and the proof command.

- **Normal work:** give it the spec's path. It enters through
  [../tdd/references/spec-intake.md](../tdd/references/spec-intake.md): it reads the
  spec instead of interviewing, builds one test at a time, runs the complexity probe
  after each green cycle, and ends with a table tying each criterion to a test.
- **Small work:** use its programmatic entry, where the request is the brief and nobody
  is interviewed. Hand it the one behaviour as an acceptance criterion, everything else
  as out of scope, and the place in the code. A bug with a known cause goes in the same
  way: the correct behaviour is the criterion, a test that fails for it comes first,
  then the fix. A change that adds no behaviour is its refactor mode instead.

Let it run to its end. If it stops with a question the spec should have answered,
answer from the spec; if the spec cannot answer, that is a gap in stage 2: ask the
operator, put the answer in `spec.md`, and continue.

## 5. Check

The session that wrote the code does not get to say it is done.

First, `git status`. The reviewer and the probe read commits, so code that is not
committed is code they do not see, and the probe calls that `ran`. Commit whatever this
run left uncommitted; the files listed as not this run's stay as they are. If something
of this run's cannot be committed, or the range below is empty, the check is
`unverified`, never passed.

The range is `<base commit>..HEAD`, with the commit from the log's `Base:` line. If the
branch was rebased and no longer contains it, use the commit
`git merge-base <base branch> HEAD` prints.

1. Normal work only: Dispatch one fresh subagent with
   [../change-gate/agents/conformance.md](../change-gate/agents/conformance.md) as
   its brief, the path to `spec.md`, the resolved range, the base branch's name, and the
   command that shows what to judge:
   `git diff <base commit>..HEAD -- . ':(exclude)docs/work'`. Do not pass
   it anything this session concluded: not a summary, not `/tdd`'s criterion
   table. That table is the claim being checked.
2. Run the profile's proof command and its extra checks.
3. Run the probe over the branch and keep its output for the summary:

   ```bash
   sh "${CLAUDE_PLUGIN_ROOT}/bin/mente-python" "${CLAUDE_PLUGIN_ROOT}/scripts/complexity_probe.py" --scope merge-base --json
   ```

   Its numbers never decide anything. If it could not run, the summary says
   `probe: unverified` and why.

Then act on what came back:

- **Missing**, **Unproven** or **Wrong**, or a failing proof command: hand exactly those
  findings back to the `tdd` skill as the next behaviours to build, prove or correct,
  then run this stage again. At most two rounds, each with its own line in the log.
  What is still open after the second goes to the operator as it is.
- **Not asked for**: do not remove it. List it in the summary; whether extra
  behaviour stays is the operator's call.
- **Cannot tell**: list it. It usually means a criterion was not observable.

If the subagent cannot be started, say the check is `unverified` and why. Never
report a check that did not run as a check that passed.

## 6. Hand over

**Decide which ending this is.** The run is *not ready* when a **Missing**, **Unproven**
or **Wrong** finding is still open, the proof command fails, or the proof command or
the reviewer is `unverified`. Otherwise it is *ready*. Nothing else makes it either.

**Then close the log, before telling the operator anything.** The last stage line is
exactly one of these, with no date in front, because Resuming searches for how it
starts:

```
handed over: waiting for /ship
```

```
stopped: not ready
```

After it, append:

- `## Learned` — each thing the check caught, and in one line what in the spec or the
  questions would have prevented it. Read the `## Learned` sections of earlier runs in
  `docs/work/` at the start of stage 2, so the same gap is not left open twice.
- `## Summary` — the summary below, as it will be printed.

On a resumed run, replace an earlier `## Learned` and `## Summary` rather than adding a
second pair. Commit `docs/work/`.

**Last, print the summary as your final message.** Small work that is ready:

```
/work <slug>: ready to ship

Request     <the request, in one line>
Size        small: <reason>
Test added  <test name>, seen failing before the change
Proof       <proof command>: passed
Branch      <branch>
Still open  <anything unresolved, uncommitted files included, or "nothing">

Type /ship when you are satisfied.
```

For a change that adds no behaviour, `Test added` reads `none: no new behaviour`.

Normal work that is ready:

```
/work <slug>: ready to ship

Size        normal: <reason>
Spec        docs/work/<slug>/spec.md (<n> criteria)
Built       <n> of <n> criteria have a test; branch <branch>
Proof       <proof command>: passed
Checked     reviewer: 0 missing, 0 unproven, 0 wrong, 1 not asked for; probe: ran
Still open  <anything unresolved, uncommitted files included, or "nothing">

Type /ship when you are satisfied.
```

Work of either size that is not ready:

```
/work <slug>: not ready to ship

Size        <size>: <reason>
Open        <each open finding, failure or unverified check, one per line>
Proof       <proof command>: <passed | failed: what failed | unverified: why>
Checked     <reviewer and probe results, or "small work: no reviewer">
Branch      <branch>

Tell me how to settle what is open, then type /work <slug> to continue.
```

**Approval 2.** When the run is ready, tell the operator to type `/ship` when they are
satisfied. That is the approval, and it is theirs alone: never push or open a pull
request from this skill, and do not start `/ship` yourself. When it is not ready, do not
tell them to.
