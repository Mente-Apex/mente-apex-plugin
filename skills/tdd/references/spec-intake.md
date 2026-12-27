# Building from a written spec or ticket

The third way into this skill. A person hands you a document instead of a
conversation: a ticket, a spec, a task out of a plan. The interview already
happened and its answers are on the page, so the job is to read them faithfully,
not to ask them again.

It fills the **same feature contract** the programmatic entry uses — behaviors, out
of scope, integration points — from the document instead of from a caller. There is
no second contract. Everything downstream (work modes, the cycle, the probe, the
finish) is the skill, unchanged.

## 1. Read it, all of it, and say which one

- Fetch the reference you were given (an issue number or URL, a file path, a plan
  and task number). Read the full body and its comments, and the **parent spec** when
  the ticket names one — a ticket is a slice, and the spec holds the decisions the
  slice inherits.
- Before anything else, **state its title** in one line. `#2` resolved against the
  wrong numbered list builds the wrong thing with total confidence; a title said out
  loud is how the person catches it.
- An ambiguous reference (two things it could mean, a number with no tracker) is a
  question, not a guess.
- **Blocked by.** If the ticket declares blockers, check them. A ticket with
  blockers that are not done is being built on ground that does not exist yet: say
  which ones are open and stop — ask when a person is there, report back when not.
- **One ticket, one run.** Several tickets handed over at once are several runs, in
  dependency order, each starting from a clean tree. Do not sweep them into one
  diff: the unit of review is the ticket.

## 2. Map the document onto the contract

Recognise the document by its **shape**, not by the tool that wrote it. Tools rename
their templates; the shapes are stable.

| The document is… | behaviors come from | out of scope comes from | integration points come from |
|---|---|---|---|
| **A ticket with acceptance criteria** (a "What to build" paragraph, a checklist, a "Blocked by" line) | each acceptance criterion; the "What to build" paragraph frames them | the parent spec's out-of-scope section, plus anything a sibling ticket owns | the parent spec's implementation decisions |
| **A spec with user stories** (problem, solution, stories, implementation and testing decisions) | the user stories, read together with the testing decisions | its out-of-scope section | its implementation decisions (modules, interfaces, schemas, contracts) |
| **A plan task with pre-written tests** (files, interfaces consumed and produced, numbered steps with test code) | the task's tests and its "produces" interfaces | the plan's other tasks, and its global constraints | the "consumes" interfaces and the named files |
| **A plain prose spec** (a `SPEC.md`, a design note, a pasted brief) | every sentence that states an observable outcome | whatever it says it will not do; say so if it says nothing | the code it names, plus what the repo shows it must touch |

Then show the mapping in **one visible block, before the first red test**:

```
Building: <title> (<reference>)
Behaviors:
  1. <criterion, in the document's own words>
  2. …
Out of scope: <from the document, or "the document names none">
Integration points: <modules / interfaces>
Test boundaries: <agreed in the document, or "none agreed — proposing: …">
Gaps: <what the document leaves open, each with the assumption taken or the question asked>
```

Use the document's own vocabulary in that block and in every test name. If the repo
has a glossary or a `docs/domain` model, its terms win over synonyms.

## 3. Gaps

A spec is rarely complete, and pretending otherwise is how a build silently decides
things nobody approved.

- A gap that **changes what gets built** — an unstated error behaviour, two
  criteria that contradict, a boundary case the criteria straddle — is one question
  when a person is there to answer it. Ask the gaps together, once, each with the
  answer you would pick.
- When nobody can answer (an autonomous run), it is a **stated assumption** in the
  block above and again in the final report, so the reviewer sees exactly what was
  decided for them.
- A gap that does not change what gets built is your call. Make it, and do not ask.
- **Never re-ask what the document answers.** The person already had that
  conversation; asking again tells them the spec was not read.

An unrecognised shape — a link to a page with no stated outcomes, a title with no
body — is not a spec. Say so and fall back to the Phase 1 interview, using whatever
the document does say as its starting point.

## 4. The spec bounds the scope, in both directions

- **Everything it asks for gets a test.** Each behavior in the block is at least one
  red-green cycle. Work them in the order that builds complexity gradually, not
  necessarily the order they are listed.
- **Nothing it did not ask for gets built.** A behaviour that is not in the document
  is not in the diff, however natural the extension looks. When the work reveals
  something the spec should have covered, flag it — in the report, as a proposed
  follow-up — and leave it out.
- **Agreed test boundaries are used as agreed.** When the document names where the
  feature is tested (its testing decisions, a plan's test files), test there and do
  not relitigate the choice mid-build. When it names none, propose the boundaries in
  the block and take the highest one that observes the behaviour.
- **A plan with pre-written tests still runs one at a time.** Take its tests in
  order: write one, watch it fail for the right reason, make it pass, measure,
  refactor, then the next. A plan that lists every test up front has done the
  thinking; it has not suspended the cycle. If a pre-written test is wrong (it
  cannot fail, or it pins something the spec does not say), say so and fix the test
  before the code.

## 5. Design triage, branch, cycle

- The **Design triage** still runs once, out loud. A spec that already carries a
  domain model, or a caller that came through `/ddd`, has answered it — say that in
  one line and move on. A spec that is silent about it has not.
- Open the working branch per [../../../docs/git-convention.md](../../../docs/git-convention.md)
  before the first file edit, named for the ticket where it has an identifier
  (`tdd/142-partial-payments`).
- Then the cycle, exactly as the skill describes it — including the probe after each
  green.

## 6. Finish with proof, not with a closed ticket

The final report adds one thing to the skill's usual one: a **criterion → test**
trace.

```
| # | Criterion (from the document) | Test(s) | Result |
|---|---|---|---|
| 1 | <criterion> | <test name> | pass |
| 2 | <criterion> | <test name>, <test name> | pass |
| 3 | <criterion> | — | NOT BUILT: <why> |
```

- **A criterion with no test** is not done, and the table says so in the row rather
  than in a footnote. Do not report the ticket as complete while one exists.
- List separately: the assumptions taken for each gap, anything flagged as outside
  the spec, and the final full-suite result.
- **Do not close the ticket**, tick its checkboxes, or comment on it unless the
  person asks in this session. Writing to a tracker is outward-facing, the same as a
  push: offer it, with the trace table as the comment body, and wait for the yes.
- Then the skill's ordinary finish: offer the commit and the PR through `/ship`;
  never auto-publish. Invoked by `/work`, follow the skill's rule for that instead:
  checkpoint commits, no offer.
