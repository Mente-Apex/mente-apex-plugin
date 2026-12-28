"""Structural guard for /work, the one command that carries a request from an
idea to a pull request.

The plugin had every stage but the first two and no thread between them: the
operator had to know which command came next. /work is that thread. These
tests pin the promises its one-page design made to the operator, because each
is a sentence a later edit could quietly drop: it asks at two points and no
others, it writes its state to files so a run can resume, the builder never
marks its own work, and it reuses the stages that already ship rather than
restating them.
"""

import re
import subprocess
from pathlib import Path

from skill_version_policy import assert_version_at_least

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = REPO_ROOT / "skills" / "work"
SKILL = SKILL_DIR / "SKILL.md"
SPEC_TEMPLATE = SKILL_DIR / "references" / "spec-template.md"
README = REPO_ROOT / "README.md"
TRIAL_README = REPO_ROOT / "evals" / "work-trial" / "README.md"


def _prose(path):
    return re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))


def _frontmatter():
    return SKILL.read_text(encoding="utf-8").split("---", 2)[1]


class TestItIsOneCommandTheOperatorTypes:
    def test_it_ships_with_a_version(self):
        assert_version_at_least(_frontmatter(), (0, 1, 0))

    def test_only_the_operator_starts_it(self):
        """`/tdd` triggers eagerly on "implement". A second skill that also
        triggers on its own would fight it for every request."""
        frontmatter = _frontmatter()
        assert "user-invocable: true" in frontmatter
        assert "disable-model-invocation: true" in frontmatter

    def test_the_description_fits_the_listing_cap(self):
        description = re.search(
            r"^description: >\n((?:  .*\n)+)", _frontmatter(), re.MULTILINE
        )
        assert description
        assert len(re.sub(r"\s+", " ", description.group(1)).strip()) <= 1536

    def test_the_readme_lists_the_command(self):
        assert "`/work" in README.read_text(encoding="utf-8")


class TestItSizesTheWorkAndSaysWhy:
    def test_the_three_sizes_are_named(self):
        prose = _prose(SKILL)
        for size in ("**Small**", "**Normal**", "**Large**"):
            assert size in prose

    def test_the_pick_is_stated_with_its_reason(self):
        assert "state the size and the reason in one line" in _prose(SKILL).lower()

    def test_the_size_is_told_to_the_operator_not_only_the_log(self):
        """Both live runs wrote the size to log.md and never said it. Nobody
        can overrule a pick they were not told about."""
        prose = _prose(SKILL)
        assert "print it to the operator before any other stage output" in prose
        hand_over = SKILL.read_text(encoding="utf-8").split("## 6. Hand over")[1]
        assert len(re.findall(r"^Size  ", hand_over, re.MULTILINE)) == 3

    def test_the_size_message_is_a_template_the_stage_cannot_end_without(self):
        """Told in prose to print the size, a live run still skipped it, while
        filling in every fenced template in the skill."""
        size_stage = (
            SKILL.read_text(encoding="utf-8")
            .split("## 1. Size")[1]
            .split("## 2. Clarify")[0]
        )
        assert size_stage.split("```")[1].strip().startswith("Size: ")
        assert "before the next tool call" in re.sub(r"\s+", " ", size_stage)

    def test_the_profile_line_waits_for_the_size_line(self):
        """Stage 0 runs first, so its one line of output has to be held back."""
        assert "goes into the size message" in _prose(SKILL)

    def test_small_work_has_its_own_summary(self):
        """The full block asks for a spec, criteria and a reviewer, none of
        which small work has."""
        hand_over = SKILL.read_text(encoding="utf-8").split("## 6. Hand over")[1]
        (small,) = [
            block for block in hand_over.split("```") if "\nTest added  " in block
        ]
        for row in ("Request", "Size", "Test added", "Proof", "Branch"):
            assert re.search(rf"^{row}  ", small, re.MULTILINE), row
        assert "Type /ship" in small
        assert "criteria" not in small
        assert "reviewer" not in small

    def test_the_operator_can_overrule_it(self):
        assert "overrule" in _prose(SKILL)

    def test_small_work_skips_the_ceremony(self):
        """The Anthropic article's first rule: the simplest path that works.
        A bug fix does not get an interview and a spec."""
        assert "no interview and no spec" in _prose(SKILL)

    def test_large_work_is_not_silently_run_as_normal(self):
        """Slicing into tickets is not built yet. Saying so is the difference
        between a first version and a harness that overpromises."""
        prose = _prose(SKILL)
        assert "not built yet" in prose
        assert "ask" in prose.lower()


class TestClarifyEndsInASpecTheBuildCanRead:
    def test_questions_come_one_at_a_time(self):
        assert "one question at a time" in _prose(SKILL).lower()

    def test_the_code_is_read_before_the_operator_is_asked(self):
        assert "never ask what the repository can answer" in _prose(SKILL).lower()

    def test_every_question_carries_a_recommended_answer(self):
        assert "recommended answer" in _prose(SKILL)

    def test_the_spec_is_written_from_the_template(self):
        assert "references/spec-template.md" in _prose(SKILL)

    def test_the_template_has_the_sections_tdd_reads(self):
        """`skills/tdd/references/spec-intake.md` fills its feature contract
        from behaviours, out of scope and integration points. A template that
        omits one sends `/tdd` back to interviewing."""
        template = SPEC_TEMPLATE.read_text(encoding="utf-8")
        for heading in (
            "## Goal",
            "## Acceptance criteria",
            "## Out of scope",
            "## Integration points",
            "## Assumptions",
        ):
            assert heading in template

    def test_acceptance_criteria_are_numbered_so_they_can_be_traced(self):
        assert re.search(
            r"^1\. ", SPEC_TEMPLATE.read_text(encoding="utf-8"), re.MULTILINE
        )


class TestTheTrialRepositoryIsMadeNotShipped:
    """`/release` counts every tracked build manifest as a component to release.
    A practice repository kept as files here stopped the first release after
    `/work` landed, so its set-up block creates it instead."""

    BUILD_MANIFESTS = {
        "pyproject.toml",
        "setup.py",
        "uv.lock",
        "package.json",
        "package-lock.json",
        "Cargo.toml",
        "Cargo.lock",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "gradle.properties",
    }

    def _set_up_block(self):
        section = TRIAL_README.read_text(encoding="utf-8").split("## Set up", 1)[1]
        return section.split("```bash\n", 1)[1].split("\n```", 1)[0]

    def test_the_root_is_the_only_component(self):
        tracked = subprocess.run(
            ["git", "ls-files"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        nested_manifests = [
            tracked_path
            for tracked_path in tracked
            if "/" in tracked_path and Path(tracked_path).name in self.BUILD_MANIFESTS
        ]
        assert nested_manifests == []

    def test_the_set_up_block_writes_every_file(self):
        block = self._set_up_block()
        for written_path in (
            "pyproject.toml",
            "README.md",
            "docs/glossary.md",
            "billing/__init__.py",
            "billing/invoice.py",
            "tests/test_invoice.py",
        ):
            assert f"cat > {written_path} <<'EOF'" in block

    def test_the_bug_is_still_planted(self):
        block = self._set_up_block()
        assert "return sum(line.unit_price_cents for line in self.lines)" in block

    def test_the_seed_commit_includes_the_lock_file(self):
        """Without it the first `uv run pytest` leaves an untracked file, and
        every trial starts with a change nobody made."""
        block = self._set_up_block()
        assert block.index("uv lock") < block.index("git add -A")

    def test_it_never_writes_into_a_directory_that_exists(self):
        block = self._set_up_block()
        assert "set -e" in block
        assert "mkdir /tmp/billing-trial\n" in block


class TestTheOperatorIsAskedAtTwoPointsOnly:
    def test_the_two_points_are_named(self):
        prose = _prose(SKILL)
        assert "Approval 1" in prose
        assert "Approval 2" in prose
        assert "Approval 3" not in prose

    def test_nothing_is_built_before_the_spec_is_approved(self):
        assert "Do not start the build until the spec is approved" in _prose(SKILL)

    def test_the_spec_stays_a_draft_until_the_operator_has_answered(self):
        """The first live run wrote the spec already marked approved."""
        prose = _prose(SKILL)
        assert "`Status: draft`" in prose
        assert "end your turn" in prose
        assert "in a later turn" in prose

    def test_an_assumed_approval_is_not_an_approval(self):
        assert "simulated or assumed approval is not an approval" in _prose(SKILL)

    def test_the_second_approval_is_the_operator_typing_ship(self):
        """`/ship` cannot be started by the model, by its own frontmatter.
        That is the approval: nothing leaves the machine unless a person
        types the command."""
        ship = (REPO_ROOT / "skills" / "ship" / "SKILL.md").read_text(encoding="utf-8")
        assert "disable-model-invocation: true" in ship
        prose = _prose(SKILL)
        assert "type `/ship`" in prose
        assert "never push or open a pull request" in prose.lower()


class TestItReusesTheStagesThatShip:
    def test_the_build_is_tdd_from_the_spec(self):
        prose = _prose(SKILL)
        assert "`tdd` skill" in prose
        assert "../tdd/references/spec-intake.md" in prose

    def test_it_does_not_write_production_code_itself(self):
        assert "writes no production code itself" in _prose(SKILL)

    def test_the_check_uses_the_conformance_brief_in_a_fresh_subagent(self):
        prose = _prose(SKILL)
        assert "../change-gate/agents/conformance.md" in prose
        assert "fresh subagent" in prose

    def test_the_reviewer_is_not_handed_the_builders_conclusions(self):
        assert "Do not pass" in _prose(SKILL)

    def test_the_complexity_probe_runs_over_the_branch(self):
        prose = _prose(SKILL)
        assert "scripts/complexity_probe.py" in prose
        assert "--scope merge-base" in prose
        assert '"${CLAUDE_PLUGIN_ROOT}/bin/mente-python"' in SKILL.read_text(
            encoding="utf-8"
        )


class TestTheCheckFeedsBackAndThenStops:
    def test_missing_and_wrong_findings_go_back_to_the_build(self):
        prose = _prose(SKILL)
        assert "Missing" in prose and "Wrong" in prose

    def test_the_loop_is_bounded(self):
        """Evaluator and builder can disagree forever. Two rounds, then the
        operator sees what is left."""
        assert "at most two rounds" in _prose(SKILL).lower()

    def test_extra_behaviour_is_shown_not_removed(self):
        assert "Not asked for" in _prose(SKILL)


class TestARunCanStopAndResume:
    def test_state_lives_in_one_folder_per_piece_of_work(self):
        assert "docs/work/<slug>/" in _prose(SKILL)

    def test_the_spec_and_the_log_are_files(self):
        prose = _prose(SKILL)
        assert "spec.md" in prose
        assert "log.md" in prose

    def test_every_stage_ends_with_a_line_in_the_log(self):
        assert "one line to `log.md`" in _prose(SKILL)

    def test_the_line_is_written_when_the_stage_ends_not_in_a_batch(self):
        """A log caught up at the end says nothing about where a run stopped."""
        assert "before starting the next" in _prose(SKILL)

    def test_a_new_session_reads_the_log_before_anything_else(self):
        prose = _prose(SKILL)
        assert "## Resuming" in SKILL.read_text(encoding="utf-8")
        assert "read its `log.md`" in prose

    def test_a_finished_run_is_recognised_by_a_line_the_skill_writes(self):
        """Resuming once looked for `shipped` as the last line. Nothing wrote
        it, and `## Learned` came after, so every run looked unfinished."""
        resuming, stages = _prose(SKILL).split("## 0. Open the run")
        for marker in ("`handed over`", "`shipped`", "`abandoned`"):
            assert marker in resuming
        assert "anywhere in the log" in resuming
        assert "handed over: waiting for /ship" in stages.split("## 6. Hand over")[1]

    def test_a_run_already_handed_over_only_repeats_its_summary(self):
        assert "print its summary again and stop" in _prose(SKILL)

    def test_a_new_request_is_not_taken_for_a_resume(self):
        assert "with no argument" in _prose(SKILL)

    def test_an_answer_to_a_waiting_run_is_not_a_new_request(self):
        """`/work the spec is approved` names no slug. Read as a request, it
        opens a second run instead of finishing the first."""
        resuming = _prose(SKILL).split("## Resuming")[1].split("## 0.")[0]
        assert "answers what an unfinished run is waiting for" in resuming

    def test_what_the_check_found_is_kept_for_next_time(self):
        assert "## Learned" in _prose(SKILL)


class TestItAdaptsToTheRepositoryItRunsIn:
    """The plugin is installed once and used in many repositories. What differs
    between them is written down in the repository, not guessed each run and
    not baked into the skill."""

    PROFILE_TEMPLATE = SKILL_DIR / "references" / "profile-template.md"

    def test_each_repository_carries_its_own_profile(self):
        assert "docs/work/profile.md" in _prose(SKILL)

    def test_the_profile_is_read_before_the_request_is_sized(self):
        text = SKILL.read_text(encoding="utf-8")
        assert text.index("## 0. Open the run") < text.index("## 1. Size")

    def test_a_missing_profile_is_detected_and_written_not_asked_for(self):
        prose = _prose(SKILL)
        assert "references/profile-template.md" in prose
        assert "detect" in prose.lower()
        assert "do not interview the operator" in prose.lower()

    def test_the_profile_covers_what_differs_between_repositories(self):
        template = self.PROFILE_TEMPLATE.read_text(encoding="utf-8")
        for heading in (
            "## Stack",
            "## Proof command",
            "## Where things are written down",
            "## Approvals",
            "## Extra checks",
            "## House rules",
        ):
            assert heading in template

    def test_the_profile_records_only_what_the_repository_already_has(self):
        """The second live run listed ruff and black as extra checks in a
        repository with neither, then installed both to satisfy the list."""
        prose = _prose(SKILL)
        assert "only what the repository already has" in prose
        assert "never listed as an extra check" in prose
        assert "Nothing is installed" in prose

    def test_the_template_carries_the_same_rule(self):
        assert "already configured" in _prose(self.PROFILE_TEMPLATE)

    def test_no_dependency_is_added_that_the_spec_does_not_name(self):
        assert (
            "never adds a dependency or tooling that the spec does not name"
            in _prose(SKILL)
        )

    def test_the_repositorys_own_instructions_outrank_the_profile(self):
        assert "CLAUDE.md" in _prose(SKILL)
        assert "wins" in _prose(SKILL)

    def test_the_profile_can_relax_the_spec_approval_but_never_the_ship_one(self):
        prose = _prose(SKILL)
        assert "Approval 2 cannot be switched off" in prose

    def test_the_proof_command_is_what_decides_green(self):
        assert "proof command" in _prose(SKILL).lower()

    def test_a_stack_tdd_has_no_adapter_for_is_said_out_loud(self):
        assert "no adapter" in _prose(SKILL)


class TestItWorksFromAnotherMachine:
    def test_nothing_about_a_run_is_kept_outside_the_repository(self):
        """Not in ~/.claude, not in the session, not in the plugin's data
        directory. Whatever a second machine needs arrives with `git pull`."""
        assert "nothing about a run is stored outside the repository" in (
            _prose(SKILL).lower()
        )

    def test_the_state_files_are_committed_on_the_working_branch(self):
        assert "commit `docs/work/`" in _prose(SKILL)

    def test_it_says_how_to_continue_elsewhere(self):
        prose = _prose(SKILL)
        assert "another machine" in prose
        assert "push the branch" in prose

    def test_local_commits_are_not_publishing(self):
        """The rule against pushing stands. A checkpoint commit on the working
        branch is what docs/git-convention.md already sanctions."""
        prose = _prose(SKILL)
        assert "../../docs/git-convention.md" in prose
        assert "never commit, push or open a pull request" not in prose.lower()
        assert "never push or open a pull request" in prose.lower()

    def test_the_readme_says_how_to_install_it_on_a_second_machine(self):
        readme = _prose(README)
        assert "On another machine" in readme


def _stage(heading):
    """One numbered stage, from its heading to the next."""
    text = SKILL.read_text(encoding="utf-8").split(f"\n## {heading}\n")[1]
    return re.sub(r"\s+", " ", text.split("\n## ")[0])


class TestARunOwnsItsBranchFromTheStart:
    def test_the_branch_is_opened_before_anything_is_written(self):
        stage = _stage("0. Open the run")
        assert (
            stage.index("tdd/<slug>")
            < stage.index("log.md")
            < stage.index("docs/work/profile.md")
        )

    def test_the_request_is_saved_verbatim(self):
        """An interrupted small run has no spec. Without the request, nothing
        in the repository says what it was for."""
        assert "word for word" in _stage("0. Open the run")

    def test_the_base_commit_is_recorded(self):
        """The reviewer is given this commit, so no later stage has to guess
        what the default branch is called."""
        assert "Base:" in _stage("0. Open the run")

    def test_a_second_run_is_never_stacked_on_the_first_ones_branch(self):
        stage = _stage("0. Open the run")
        assert "another run's branch" in stage
        assert "ask whether to finish that one first" in stage

    def test_the_operators_own_changes_are_never_committed(self):
        assert "never commit them" in _stage("0. Open the run")

    def test_a_run_is_found_from_the_default_branch_too(self):
        resuming = _prose(SKILL).split("## Resuming")[1].split("## 0.")[0]
        assert "`tdd/*`" in resuming


class TestSmallWorkHasADefinedWayIntoTdd:
    def test_the_request_is_the_brief_and_nobody_is_interviewed(self):
        stage = _stage("4. Build")
        assert "programmatic" in stage
        assert "the request is the brief" in stage

    def test_a_bug_with_an_unknown_cause_goes_to_debug(self):
        assert "cause is unknown" in _stage("1. Size")
        assert "debug skill" in _stage("1. Size")


class TestTheCheckSeesTheCode:
    def test_the_build_commits_each_green_cycle(self):
        assert "commit each green cycle" in _stage("4. Build")

    def test_the_code_is_committed_before_the_check(self):
        """The reviewer and the probe read commits. Over uncommitted code the
        probe reports `ran` with no functions, which looks like a clean bill."""
        stage = _stage("5. Check")
        assert stage.index("git status") < stage.index("Dispatch one fresh subagent")
        assert "`unverified`" in stage

    def test_the_reviewer_gets_a_resolved_range_without_the_run_files(self):
        stage = _stage("5. Check")
        assert "<base commit>..HEAD" in stage
        assert ":(exclude)docs/work" in stage

    def test_unproven_goes_back_to_the_build_like_missing(self):
        assert "**Missing**, **Unproven** or **Wrong**" in _stage("5. Check")


class TestAFailedRunSaysSo:
    def test_not_ready_has_its_own_ending(self):
        hand_over = SKILL.read_text(encoding="utf-8").split("## 6. Hand over")[1]
        not_ready = [
            block for block in hand_over.split("```") if "not ready to ship" in block
        ]
        assert len(not_ready) == 1
        assert "/ship" not in not_ready[0].replace("not ready to ship", "")

    def test_what_makes_a_run_not_ready(self):
        stage = _stage("6. Hand over")
        assert "proof command fails" in stage
        assert "`unverified`" in stage

    def test_its_log_line_leaves_the_run_resumable(self):
        assert "stopped: not ready" in _stage("6. Hand over")
        resuming = _prose(SKILL).split("## Resuming")[1].split("## 0.")[0]
        assert "`stopped: not ready` is not finished" in resuming

    def test_the_summary_is_the_last_thing_that_happens(self):
        """Told to print and stop, an agent that stops leaves the log open and
        the next `/work` takes the run for unfinished."""
        stage = _stage("6. Hand over")
        assert (
            stage.index("handed over: waiting for /ship")
            < stage.index("## Learned")
            < stage.index("Commit `docs/work/`")
            < stage.index("final message")
        )
