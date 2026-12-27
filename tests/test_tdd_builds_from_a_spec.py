"""`/tdd` can be handed a written spec or ticket, not only a conversation.

The skill had two ways in: interview a person, or accept a calling contract from
another skill. A third case fell between them and is now the common one — a person
arrives with the interview already done and written down: a ticket with acceptance
criteria, a spec with testing decisions, a task out of a plan. Interactive mode
re-interviewed them about things the document settles. Programmatic mode skipped the
questions but assumed a caller had already shaped the contract, which a person
pasting an issue link has not.

Net effect: the spec-first flows people actually run (grill → spec → tickets → build)
had no clean seam into this engine, so the build step went to whichever generic
"implement" command was nearest — one that commits to the current branch and never
measures anything.

These tests pin the intake: that it exists, that it maps a document onto the
existing feature contract rather than inventing a second one, that the spec bounds
the scope in both directions, and that the run ends by proving each criterion rather
than by closing the ticket.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TDD = REPO_ROOT / "skills" / "tdd" / "SKILL.md"
INTAKE = REPO_ROOT / "skills" / "tdd" / "references" / "spec-intake.md"


def _prose(path):
    """The file with runs of whitespace collapsed, so an assertion pins the
    wording and not where the line happened to wrap."""
    return " ".join(path.read_text(encoding="utf-8").split())


def tdd():
    return _prose(TDD)


def intake():
    return _prose(INTAKE)


def frontmatter():
    return TDD.read_text(encoding="utf-8").split("---")[1]


class TestTheThirdWayInExists:
    def test_the_skill_names_a_written_spec_entry(self):
        assert "**From a written spec or ticket**" in tdd()

    def test_it_sits_with_the_other_entry_modes(self):
        """It is a way of being invoked, so it belongs where the other two are
        described — before the work modes, which are a separate axis."""
        text = tdd()

        assert (
            text.index("## How you were invoked")
            < text.index("**From a written spec or ticket**")
            < text.index("## Work modes")
        )

    def test_the_description_advertises_it(self):
        """A skill is found by its description. An entry nobody can discover is
        an entry that does not exist."""
        assert "written spec or ticket" in " ".join(frontmatter().split())

    def test_the_reference_is_linked_from_the_skill(self):
        assert "(references/spec-intake.md)" in tdd()
        assert INTAKE.is_file()


class TestTheDocumentReplacesTheInterview:
    def test_it_does_not_re_interview_what_the_spec_settles(self):
        text = tdd()

        assert "The interview already happened" in text
        assert "never re-ask what the document answers" in text

    def test_it_reads_the_whole_thing_and_says_which_one(self):
        """`#2` resolved against the wrong numbered list is a real failure of
        ticket-driven builds; stating the title first makes it visible."""
        text = intake()

        assert "state its title" in text
        assert "parent spec" in text

    def test_it_maps_onto_the_existing_feature_contract(self):
        """One contract, three ways to fill it. A second contract would be a
        second thing for callers to keep stable."""
        text = intake()

        for field in ("behaviors", "out of scope", "integration points"):
            assert field in text
        assert "same feature contract" in text

    def test_the_mapping_is_shown_before_the_first_test(self):
        text = intake()

        assert "one visible block" in text
        assert "before the first red test" in text

    def test_a_gap_is_a_question_only_when_someone_can_answer(self):
        text = intake()

        assert "changes what gets built" in text
        assert "stated assumption" in text


class TestTheSpecBoundsTheScope:
    def test_behaviour_the_spec_did_not_ask_for_is_not_built(self):
        text = intake()

        assert "not in the document" in text
        assert "flag it" in text

    def test_agreed_test_boundaries_are_used_not_relitigated(self):
        text = intake()

        assert "test boundaries" in text
        assert "do not relitigate" in text

    def test_unfinished_blockers_stop_the_run(self):
        """A ticket whose blockers are open is being built on ground that does
        not exist yet."""
        text = intake()

        assert "Blocked by" in text
        assert "blockers that are not done" in text

    def test_one_ticket_is_one_run(self):
        assert "One ticket, one run" in intake()

    def test_pre_written_tests_are_still_taken_one_at_a_time(self):
        """A plan that lists every test up front does not suspend the law this
        skill exists for."""
        text = intake()

        assert "pre-written" in text
        assert "one at a time" in text


class TestItEndsWithProofNotWithAClosedTicket:
    def test_every_criterion_is_traced_to_a_test(self):
        text = intake()

        assert "criterion → test" in text
        assert "A criterion with no test" in text

    def test_the_ticket_is_left_for_the_person_to_close(self):
        """Ticking boxes on a tracker is outward-facing, like a push."""
        text = intake()

        assert "Do not close the ticket" in text
        assert "outward-facing" in text

    def test_the_design_triage_still_runs_once(self):
        """A spec can settle the domain question, but silence about it cannot."""
        text = intake()

        assert "Design triage" in text

    def test_the_usual_branch_and_finish_rules_are_unchanged(self):
        text = intake()

        assert "git-convention.md" in text
        assert "/ship" in text


class TestTheShapesItRecognises:
    def test_it_recognises_documents_by_shape_not_by_tool(self):
        """Tools rename their templates; a ticket with acceptance criteria is
        still a ticket with acceptance criteria."""
        text = intake()

        for shape in (
            "A ticket with acceptance criteria",
            "A spec with user stories",
            "A plan task with pre-written tests",
            "A plain prose spec",
        ):
            assert shape in text

    def test_an_unrecognised_shape_degrades_to_the_interview(self):
        text = intake()

        assert "fall back to the Phase 1 interview" in text


class TestWorkMayDriveIt:
    """/work reviews commits, so code left in the working tree is code its
    reviewer never sees. Programmatic mode alone forbids every commit."""

    def test_each_green_cycle_is_committed_and_the_offer_is_skipped(self):
        finishing = tdd().split("## Finishing")[1]

        assert "**Invoked by `/work`**" in finishing
        assert "commit each green cycle" in finishing
        assert "skip the offer" in finishing

    def test_the_intake_defers_to_that_rule(self):
        assert "Invoked by `/work`" in intake()

    def test_a_bug_with_a_known_cause_is_a_behaviour_to_add(self):
        bugfixes = (
            tdd().split("**Not this skill: bugfixes.**")[1].split("## Phase 1")[0]
        )

        assert "cause is already known" in bugfixes
        assert "debug skill" in bugfixes
