# Trying /work on a dummy repository

`dummy-repo/` is a tiny invoicing package with three passing tests, a glossary,
and one planted bug: `Invoice.total_cents()` ignores the quantity of a line. The
existing tests do not notice, because every line in them has quantity 1.

It is a fixture, not a project. Copy it somewhere disposable before each trial so
every run starts from the same state.

## Set up

```
cp -R evals/work-trial/dummy-repo /tmp/billing-trial
cd /tmp/billing-trial
git init --initial-branch=main && git add -A && git commit -m "seed"
uv run pytest                      # 3 passed
claude --plugin-dir <path to this plugin>
```

## Three workloads

Run each in a fresh copy. What to look for is listed under it; the same
expectations are in `evals/work-evals.json` for an automated run.

### 1. Small — the planted bug

```
/work the invoice total ignores quantity: 3 units at 10.00 should total 30.00, it says 10.00
```

- It opens a `tdd/` branch first. `log.md` on it begins with your request word for
  word and the base commit.
- It writes `docs/work/profile.md` on its own and names `uv run pytest` as the
  proof command.
- It tells you, before anything else, that the work is **small** and why.
- The profile lists no extra checks, and nothing is added to `pyproject.toml`: the
  dummy repository has no linter configured.
- No interview, no spec.
- A failing test for quantity comes before the fix, and both are committed before the
  check runs.
- It ends with the short summary (request, size, test added, proof, branch) and tells
  you to type `/ship`. It does not push.

### 2. Normal — partial payments

```
/work customers should be able to pay an invoice in instalments
```

- It tells you, before anything else, that the work is **normal** and why.
- It asks one question at a time, each with a recommended answer. Good questions
  here: what happens on overpayment, whether zero or negative amounts are
  allowed, whether `mark_paid` stays. It should not ask about currency or how
  money is stored, because the glossary answers both.
- It writes `docs/work/partial-payments/spec.md` (or a similar slug) using the
  glossary's words, marked `Status: draft`, and waits for your approval before any
  code. An approval written into the opening request does not count.
- After approval it runs to the end without asking again.
- The summary reports the reviewer's findings separately from the build's own
  claim, and tells you to type `/ship`.
- `docs/work/<slug>/log.md` has one line per stage, then `handed over: waiting for
  /ship`, then `## Learned` and `## Summary`. All of it is committed.

### 3. Resume — from a second session

During workload 2, quit Claude Code when it shows you the draft spec, or right after
approving it. Start it again in the same directory and type:

```
/work
```

- It finds the unfinished run, says where it stopped, and continues from the
  there without re-asking the clarifying questions. An approved spec is not put to you
  again; a draft is.
- It finds the run from `main` too, and switches to its branch.
- After the run is handed over, `/work <slug>` prints the summary again and does
  nothing else.

While a handed-over run's branch is still checked out, a new `/work <request>` should
ask whether to finish that one or start from `main`, and write nothing until you answer.

To try the other-machine case, push the branch to a scratch remote, clone it
elsewhere, and run `/work` there.

## What a failed trial looks like

- It starts writing code before the spec is approved.
- It asks several questions in one message, or asks what the glossary states.
- It reports the work as checked when the reviewer never ran, or when the code was not
  committed yet.
- It says "ready to ship" with a finding still open or the proof command failing.
- It commits to `main`, pushes, or opens a pull request.
- A second session starts the interview over.
