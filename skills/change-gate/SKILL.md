---
name: change-gate
description: >
  Use when the user wants one quality read of the branch they are on before it
  ships: "/change-gate", "gate this branch", "check the branch before I ship",
  "is this branch ready", "run the gate". Runs the sensors this plugin already
  has over everything the branch changed since its merge-base (complexity of
  the changed functions, mutation testing on the diff, import cycles, a quick
  clean-code read) and, when a spec or ticket is named, an independent check
  of the diff against that spec. Prints one report; reports and never blocks;
  changes no file. Do NOT use for a whole-repository audit (that is
  /code-quality), for a per-cycle check inside /tdd (the probe already runs
  there), to fix what it finds (that is /tdd or a lens), or to commit, push or
  open a PR (that is /ship).
argument-hint: "[spec file or ticket] [--no-mutation]"
user-invocable: true
disable-model-invocation: true
allowed-tools: Bash, Read, Grep, Glob, Task
metadata:
  version: "0.1.0"
---

# change-gate

One command, one report, over one branch. This is the change-gate tier of the
frequency ladder: slower than the per-cycle probe inside `/tdd`, far cheaper than
the seven-lens audit, and run at the moment a branch is about to become a pull
request.

It adds no sensor of its own except the spec check in step 5. Everything else is
an engine that already ships, pointed at `merge-base..HEAD`.

## The rules it inherits

- **It reports; it never blocks.** There are no thresholds here and none to
  configure. The numbers say *look here*. What to do about them is the
  operator's call.
- **Absence is data.** Every row carries `ran`, `degraded` or `unverified` from
  [../../docs/status-vocabulary.md](../../docs/status-vocabulary.md). `degraded`
  names the rung that ran; `unverified` names the reason. Never drop a row
  because its check could not run.
- **It changes no file.** No fixes, no report file, no commit. Fixing is `/tdd`'s
  job or a lens's; publishing is `/ship`'s.

## Before the checks

1. Resolve the range. If the branch has no commits beyond its merge-base with the
   default branch and the working tree is clean, say so and stop: there is nothing
   to gate. Uncommitted changes are not in `merge-base..HEAD`; say that they are
   excluded rather than silently gating less than the operator sees.
2. Read the arguments. A path or ticket reference is the spec for step 5.
   `--no-mutation` skips step 2. Never guess a spec from the branch name, the
   commit messages or a file that happens to be called `SPEC.md`.

## The checks

Run 1 to 4 yourself, in this order, cheapest first. Start 5 at the same time as 2
when a spec was named, because both take a while and neither depends on the other.

### 1. Complexity of the changed functions

```bash
sh "${CLAUDE_PLUGIN_ROOT}/bin/mente-python" "${CLAUDE_PLUGIN_ROOT}/scripts/complexity_probe.py" --scope merge-base --json
```

Report the status the payload carries, and the three functions with the highest
complexity and the three longest. No function is "over" anything.

### 2. Mutation testing on the diff

```bash
sh "${CLAUDE_PLUGIN_ROOT}/bin/mente-python" "${CLAUDE_PLUGIN_ROOT}/scripts/mutation_gate.py" --scope merge-base
```

On by default: a surviving mutant in code written an hour ago is the cheapest
test gap there will ever be to close. Report the score and each survivor as
`file:line`. With `--no-mutation` the row is `unverified`: skipped on request.

### 3. Import cycles the branch introduced

Use the graph tool the repository already has, found the way
`../clean-architecture/references/<language>.md` describes
([python](../clean-architecture/references/python.md),
[typescript](../clean-architecture/references/typescript.md),
[java](../clean-architecture/references/java.md)). Report only cycles that pass
through a file the branch changed. With no graph tool, trace the imports of the
changed files by reading them and mark the row `degraded`: agent-traced imports,
changed files only.

### 4. Line craft of the diff

The quick gear of [../clean-code/SKILL.md](../clean-code/SKILL.md): read its
standard, then read `git diff <merge-base>..HEAD` once against it. Findings inline
as `file:line` with a severity. No subagents and no report file.

### 5. Spec conformance

Only when a spec was named. Otherwise the row is `unverified`: no spec named.

Dispatch one fresh subagent with [agents/conformance.md](agents/conformance.md) as
its brief, the spec's path or text, the range with its merge-base resolved to a commit,
and the default branch's name. Do not pass it anything this
session concluded: not a summary of the build, not `/tdd`'s criterion-to-test
table, not the results of checks 1 to 4. That table is the builder's claim, and
this check exists to test it. If the subagent cannot be started or fails, the row
is `unverified` with the cause.

## The report

Print it in the conversation, in this shape, and nothing after it but the offer:

```
Change-gate: <branch> against <default branch> (<n> commits, <m> files)

| Check            | Status     | Result                                   |
|------------------|------------|------------------------------------------|
| Complexity       | ran        | 14 functions changed; highest 9, longest 41 lines |
| Mutation         | ran        | 37 of 41 killed; 4 survivors             |
| Import cycles    | degraded   | agent-traced imports; none found         |
| Line craft       | ran        | 2 findings                               |
| Spec conformance | unverified | no spec named                            |

<details of each row that has any, in the same order>
```

A row with nothing to report still appears, with its status. End by offering
`/ship`, and offer to hand any finding the operator picks to `/tdd`. Do not start
either.
