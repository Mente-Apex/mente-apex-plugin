"""Structural guard for /change-gate, the per-branch tier of the frequency ladder.

The ladder (2026-07-30 quality-in-the-loop design §2) names four tiers and for
five months shipped three: nothing ran the existing sensors together over a
branch. This skill is that missing entry point. It is deliberately thin, so
what these tests pin is the set of rules it must inherit rather than restate:
it reports and never blocks, absence is data, it writes no code, and the one
check that reads the spec runs in a context that did not write the code.
"""

import re
from pathlib import Path

from skill_version_policy import assert_version_at_least

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL = REPO_ROOT / "skills" / "change-gate" / "SKILL.md"
CONFORMANCE_BRIEF = REPO_ROOT / "skills" / "change-gate" / "agents" / "conformance.md"
README = REPO_ROOT / "README.md"


def _prose(path):
    return re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))


def _frontmatter():
    return SKILL.read_text(encoding="utf-8").split("---", 2)[1]


class TestItIsACommandNotAReflex:
    def test_it_ships_with_a_version(self):
        assert_version_at_least(_frontmatter(), (0, 1, 0))

    def test_only_the_operator_starts_it(self):
        """A gate the model may start on its own is a gate that runs on every
        small edit, which is the cycle-gate's job and costs a mutation run."""
        frontmatter = _frontmatter()
        assert "user-invocable: true" in frontmatter
        assert "disable-model-invocation: true" in frontmatter

    def test_it_is_given_no_tool_that_writes_a_file(self):
        allowed = re.search(r"^allowed-tools:(.*)$", _frontmatter(), re.MULTILINE)
        assert allowed, "the skill must restrict its tools"
        tools = {tool.strip() for tool in allowed.group(1).split(",")}
        assert tools.isdisjoint({"Edit", "Write", "MultiEdit", "NotebookEdit"})

    def test_the_description_fits_the_listing_cap(self):
        description = re.search(
            r"^description: >\n((?:  .*\n)+)", _frontmatter(), re.MULTILINE
        )
        assert description
        assert len(re.sub(r"\s+", " ", description.group(1)).strip()) <= 1536


class TestItRunsWhatAlreadyExists:
    def test_the_range_is_the_branch_since_its_merge_base(self):
        assert "--scope merge-base" in _prose(SKILL)

    def test_complexity_comes_from_the_probe(self):
        prose = _prose(SKILL)
        assert "scripts/complexity_probe.py" in prose
        assert "--json" in prose

    def test_mutation_comes_from_the_mutation_gate_and_can_be_skipped(self):
        prose = _prose(SKILL)
        assert "scripts/mutation_gate.py" in prose
        assert "--no-mutation" in prose

    def test_every_engine_is_reached_through_the_launcher(self):
        commands = re.findall(
            r"^\s*sh .*$", SKILL.read_text(encoding="utf-8"), re.MULTILINE
        )
        assert commands, "the skill must show its commands"
        for command in commands:
            assert '"${CLAUDE_PLUGIN_ROOT}/bin/mente-python"' in command

    def test_import_cycles_defer_to_the_clean_architecture_references(self):
        prose = _prose(SKILL)
        assert "../clean-architecture/references/" in prose
        assert "degraded" in prose

    def test_line_craft_is_the_clean_code_quick_gear(self):
        prose = _prose(SKILL)
        assert "../clean-code/SKILL.md" in prose
        assert "quick" in prose.lower()


class TestItReportsAndNeverBlocks:
    def test_it_says_so(self):
        assert "reports; it never blocks" in _prose(SKILL)

    def test_it_ships_no_thresholds(self):
        """Verdict §4.2: a number that fails a branch is a number someone
        games. The probe's numbers point, here as everywhere."""
        assert "no thresholds" in _prose(SKILL).lower()

    def test_every_row_carries_a_status_from_the_shared_vocabulary(self):
        prose = _prose(SKILL)
        assert "../../docs/status-vocabulary.md" in prose
        for status in ("ran", "degraded", "unverified"):
            assert f"`{status}`" in prose

    def test_a_check_that_could_not_run_is_a_row_not_an_omission(self):
        assert "never drop a row" in _prose(SKILL).lower()

    def test_it_changes_no_code_and_publishes_nothing(self):
        prose = _prose(SKILL)
        assert "changes no file" in prose
        assert "/ship" in prose


class TestSpecConformanceIsAnIndependentRead:
    def test_without_a_named_spec_the_row_is_unverified(self):
        assert "`unverified`: no spec named" in _prose(SKILL)

    def test_the_spec_is_never_guessed(self):
        assert "never guess" in _prose(SKILL).lower()

    def test_it_runs_in_a_fresh_subagent_with_the_brief(self):
        prose = _prose(SKILL)
        assert "agents/conformance.md" in prose
        assert "fresh subagent" in prose

    def test_the_brief_asks_the_three_questions(self):
        brief = _prose(CONFORMANCE_BRIEF)
        assert "asked for and the diff lacks" in brief
        assert "does that the spec did not ask for" in brief
        assert "implemented but wrong" in brief

    def test_code_no_test_would_miss_has_its_own_heading(self):
        """Filed under Missing it reads as unbuilt; left in prose, a caller that
        acts on headings never sees it."""
        assert "\n## Unproven\n" in CONFORMANCE_BRIEF.read_text(encoding="utf-8")

    def test_the_range_is_a_resolved_commit_without_the_run_files(self):
        brief = _prose(CONFORMANCE_BRIEF)
        assert "<base commit>..HEAD" in brief
        assert "docs/work/" in brief

    def test_every_finding_quotes_the_spec(self):
        assert "quote the spec line" in _prose(CONFORMANCE_BRIEF).lower()

    def test_the_reviewer_is_given_the_diff_and_the_spec_and_nothing_else(self):
        brief = _prose(CONFORMANCE_BRIEF)
        assert "the diff and the spec" in brief
        assert "read-only" in brief.lower()

    def test_the_builders_own_trace_is_not_evidence(self):
        """`/tdd`'s spec intake ends with a criterion-to-test table. That is
        the claim under review, so the reviewer must not be handed it."""
        assert "Do not pass" in _prose(SKILL)


class TestItIsDocumented:
    def test_the_readme_lists_the_command(self):
        assert "`/change-gate" in README.read_text(encoding="utf-8")
