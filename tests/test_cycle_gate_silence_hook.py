"""Behaviour of the Stop hook that enforces the cycle-gate's one blocking rule.

Verdict §2 ruled that the complexity probe's numbers never block and that
silence does: code was written under `/tdd` and the probe was neither run nor
explained. `scripts/complexity_probe.py` records why its own CLI could not
enforce that — a process cannot observe that it was never started. This hook
can, because the harness hands it the session transcript.

The transcript's shape belongs to Claude Code, not to this plugin. So half of
these tests pin the opposite direction: on anything the hook does not
recognise it lets the stop through and says so. A guard that blocks when it is
confused gets uninstalled, and then there is no guard.
"""

import io
import json
import os
import shlex
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

import cycle_gate_silence

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
HOOKS_JSON = PLUGIN_ROOT / "hooks" / "hooks.json"
PROBE_COMMAND = (
    'sh "$CLAUDE_PLUGIN_ROOT/bin/mente-python" '
    '"$CLAUDE_PLUGIN_ROOT/scripts/complexity_probe.py" --scope working-tree --gate'
)


def prompt(text="add partial payments"):
    return {"type": "user", "message": {"role": "user", "content": text}}


def prompt_at(moment, text="add partial payments"):
    """A prompt carrying the timestamp Claude Code records on every entry."""
    stamp = datetime.fromtimestamp(moment, UTC).isoformat().replace("+00:00", "Z")
    return {**prompt(text), "timestamp": stamp}


def tool_result(tool_use_id="t", **extra):
    """How the harness records a tool's output: a `user` entry that no person
    typed. It must not be mistaken for the start of a new turn."""
    return {
        "type": "user",
        "message": {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": tool_use_id,
                    "content": "ok",
                    **extra,
                }
            ],
        },
    }


def assistant(*blocks, **extra):
    return {
        "type": "assistant",
        "message": {"role": "assistant", "content": list(blocks)},
        **extra,
    }


def edit(path, tool="Edit", tool_use_id="t"):
    return {
        "type": "tool_use",
        "id": tool_use_id,
        "name": tool,
        "input": {"file_path": path},
    }


def bash(command):
    return {
        "type": "tool_use",
        "id": "t",
        "name": "Bash",
        "input": {"command": command},
    }


def say(text):
    return {"type": "text", "text": text}


@pytest.fixture
def transcript(tmp_path):
    def write(*entries):
        path = tmp_path / "session.jsonl"
        path.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
        return str(path)

    return write


def decide(transcript_path, branch="tdd/partial-payments", environ=None, **payload):
    return cycle_gate_silence.decide(
        {"transcript_path": transcript_path, "cwd": "/repo", **payload},
        branch_of=lambda cwd: branch,
        root_of=lambda cwd: Path("/repo"),
        is_file=lambda path: True,
        environ=environ if environ is not None else {},
    )


class TestSilenceBlocks:
    def test_code_edited_and_the_probe_never_mentioned(self, transcript):
        decision = decide(
            transcript(prompt(), assistant(edit("src/payments.py")), tool_result())
        )

        assert decision.blocks

    def test_the_reason_tells_the_agent_both_ways_out(self, transcript):
        decision = decide(transcript(prompt(), assistant(edit("src/payments.py"))))

        assert "complexity_probe.py" in decision.reason
        assert "--gate" in decision.reason
        assert "or state" in decision.reason
        assert "src/payments.py" in decision.reason

    @staticmethod
    def _command_in(reason):
        (line,) = [line for line in reason.splitlines() if "--gate" in line]
        return shlex.split(line)

    def test_the_command_it_gives_needs_no_environment_variable(self, transcript):
        """`$CLAUDE_PLUGIN_ROOT` is set for the hook, not for the agent's
        shell: a live run found it empty and the command failed."""
        reason = decide(transcript(prompt(), assistant(edit("src/a.py")))).reason

        assert "$CLAUDE_PLUGIN_ROOT" not in reason
        shell, launcher, probe, *_ = self._command_in(reason)
        assert shell == "sh"
        assert "changed during this turn" in reason
        assert Path(launcher) == PLUGIN_ROOT / "bin" / "mente-python"
        assert Path(probe) == PLUGIN_ROOT / "scripts" / "complexity_probe.py"
        assert Path(launcher).is_file() and Path(probe).is_file()

    def test_the_command_survives_a_plugin_path_with_spaces(self, monkeypatch):
        root = Path("/Users/some one/plugin")
        monkeypatch.setattr(cycle_gate_silence, "PLUGIN_ROOT", root)

        reason = cycle_gate_silence._block_reason(
            [Path("/repo/src/a.py")], Path("/repo")
        )
        command = self._command_in(reason)

        assert command[1] == str(root / "bin" / "mente-python")

    def test_a_probe_run_before_the_last_edit_does_not_cover_it(self, transcript):
        """The rule is per green cycle. A measurement taken before the code
        changed again is a measurement of other code."""
        decision = decide(
            transcript(
                prompt(),
                assistant(edit("src/payments.py")),
                assistant(bash(PROBE_COMMAND)),
                assistant(edit("src/payments.py")),
            )
        )

        assert decision.blocks

    @pytest.mark.parametrize("tool", ["Write", "MultiEdit"])
    def test_every_file_writing_tool_counts_as_an_edit(self, transcript, tool):
        decision = decide(
            transcript(prompt(), assistant(edit("src/payments.py", tool=tool)))
        )

        assert decision.blocks

    def test_an_earlier_turns_probe_does_not_cover_this_turn(self, transcript):
        decision = decide(
            transcript(
                prompt(),
                assistant(edit("src/a.py")),
                assistant(bash(PROBE_COMMAND)),
                prompt("now the refund path"),
                assistant(edit("src/b.py")),
            )
        )

        assert decision.blocks


class TestOnlyAnEditThatHappenedHereCounts:
    def test_an_edit_the_operator_rejected_is_not_an_edit(self, transcript):
        decision = decide(
            transcript(
                prompt(), assistant(edit("src/a.py")), tool_result(is_error=True)
            )
        )

        assert not decision.blocks

    def test_a_failed_edit_does_not_excuse_the_one_that_succeeded(self, transcript):
        decision = decide(
            transcript(
                prompt(),
                assistant(edit("src/a.py", tool_use_id="first")),
                tool_result("first", is_error=True),
                assistant(edit("src/b.py", tool_use_id="second")),
                tool_result("second"),
            )
        )

        assert decision.blocks
        assert "src/b.py" in decision.reason
        assert "src/a.py" not in decision.reason

    @pytest.mark.parametrize("path", ["/tmp/scratch.py", "../other/a.py"])
    def test_a_file_outside_the_repository_is_not_its_business(self, transcript, path):
        assert not decide(transcript(prompt(), assistant(edit(path)))).blocks

    def test_an_absolute_path_inside_the_repository_is(self, transcript):
        assert decide(transcript(prompt(), assistant(edit("/repo/src/a.py")))).blocks

    def test_a_file_that_is_gone_has_nothing_to_measure(self, transcript):
        decision = cycle_gate_silence.decide(
            {
                "transcript_path": transcript(prompt(), assistant(edit("src/a.py"))),
                "cwd": "/repo",
            },
            branch_of=lambda cwd: "tdd/x",
            root_of=lambda cwd: Path("/repo"),
            is_file=lambda path: False,
            environ={},
        )

        assert not decision.blocks

    def test_a_line_separator_inside_a_string_does_not_split_the_entry(self, tmp_path):
        """U+2028 is legal inside a JSON string; `str.splitlines` breaks on it."""
        entries = [prompt(), assistant(say("one\u2028two"), edit("src/a.py"))]
        path = tmp_path / "session.jsonl"
        path.write_text(
            "\n".join(json.dumps(entry, ensure_ascii=False) for entry in entries),
            encoding="utf-8",
        )

        assert decide(str(path)).blocks

    def test_every_suffix_it_names_is_one_the_probe_can_measure(self):
        lizard_languages = pytest.importorskip("lizard_languages")
        readable = {
            f".{suffix}".lower()
            for language in lizard_languages.languages()
            for suffix in language.ext
        }

        assert readable >= cycle_gate_silence._MEASURABLE_SUFFIXES
        assert {".mjs", ".cjs", ".cxx"} <= cycle_gate_silence._MEASURABLE_SUFFIXES
        assert "NotebookEdit" not in cycle_gate_silence._FILE_WRITING_TOOLS


class TestAPausedSessionIsNotADoneOne:
    def test_it_waits_while_a_background_task_is_in_flight(self, transcript):
        decision = decide(
            transcript(prompt(), assistant(edit("src/a.py"))),
            background_tasks=[{"id": "b", "type": "shell", "status": "running"}],
        )

        assert not decision.blocks

    def test_an_empty_task_list_is_a_finished_session(self, transcript):
        decision = decide(
            transcript(prompt(), assistant(edit("src/a.py"))), background_tasks=[]
        )

        assert decision.blocks

    @pytest.mark.parametrize(
        "entry",
        [
            {
                **prompt("<task-notification>done</task-notification>"),
                "origin": {"kind": "task-notification"},
            },
            {**prompt("This session is being continued"), "isCompactSummary": True},
            {**prompt("look for callers"), "isSidechain": True},
            {**prompt("a hook said something"), "isMeta": True},
        ],
        ids=["notification", "compaction", "subagent prompt", "meta"],
    )
    def test_what_the_harness_writes_does_not_start_a_turn(self, transcript, entry):
        """Otherwise the edit waited for above is forgotten on the wake-up."""
        decision = decide(
            transcript(
                prompt(), assistant(edit("src/a.py")), entry, assistant(say("Done."))
            )
        )

        assert decision.blocks

    def test_a_person_speaking_through_a_notification_does(self, transcript):
        """Project sessions deliver the operator's messages under the same
        origin; only the harness's own envelope is discounted."""
        entry = {**prompt("now explain it"), "origin": {"kind": "task-notification"}}
        decision = decide(
            transcript(prompt(), assistant(edit("src/a.py")), entry, assistant(say("")))
        )

        assert not decision.blocks


class TestWhatCountsAsAnAnswer:
    @pytest.mark.parametrize(
        "command",
        [
            PROBE_COMMAND,
            "P=/plugin; sh $P/bin/mente-python $P/scripts/complexity_probe.py --gate",
            "cd /repo && python3 -I scripts/complexity_probe.py | tail -3",
            "uv run --no-project python scripts/complexity_probe.py",
            "uv run scripts/complexity_probe.py",
            "out=$(sh /p/bin/mente-python /p/scripts/complexity_probe.py)",
            "echo it's green; python3 scripts/complexity_probe.py",
        ],
    )
    def test_running_the_probe(self, transcript, command):
        decision = decide(
            transcript(prompt(), assistant(edit("src/a.py")), assistant(bash(command)))
        )

        assert not decision.blocks

    @pytest.mark.parametrize(
        "command",
        [
            "ls scripts/complexity_probe.py",
            "cat /plugin/scripts/complexity_probe.py",
            "uv run pytest tests/test_complexity_probe.py",
            "grep -n scope scripts/complexity_probe.py",
        ],
    )
    def test_naming_the_script_is_not_running_it(self, transcript, command):
        decision = decide(
            transcript(prompt(), assistant(edit("src/a.py")), assistant(bash(command)))
        )

        assert decision.blocks

    @pytest.mark.parametrize(
        "sentence",
        [
            "No probe for this language.",
            "Probe skipped: lizard is absent.",
            "The complexity probe is pointless here.",
            "probe: unverified",
            "I couldn't run the probe.",
            "`complexity_probe.py` printed CC 2.",
        ],
    )
    def test_a_sentence_about_the_probe(self, transcript, sentence):
        decision = decide(
            transcript(prompt(), assistant(edit("src/a.py")), assistant(say(sentence)))
        )

        assert not decision.blocks

    @pytest.mark.parametrize(
        "sentence",
        [
            "Added the k8s readiness probe endpoint.",
            "The health probe returns 200. All tests ran.",
        ],
    )
    def test_a_sentence_about_some_other_probe(self, transcript, sentence):
        decision = decide(
            transcript(prompt(), assistant(edit("src/a.py")), assistant(say(sentence)))
        )

        assert decision.blocks


class TestAnAnswerOfAnyKindPasses:
    def test_the_probe_ran_after_the_last_edit(self, transcript):
        decision = decide(
            transcript(
                prompt(),
                assistant(edit("src/payments.py")),
                tool_result(),
                assistant(bash(PROBE_COMMAND)),
            )
        )

        assert not decision.blocks

    def test_a_stated_reason_after_the_last_edit(self, transcript):
        """Verdict §2: `unverified` with a reason is a complete answer. The
        hook checks that something was said, never whether it was good."""
        decision = decide(
            transcript(
                prompt(),
                assistant(edit("src/payments.py")),
                assistant(say("No complexity probe this cycle: lizard is absent.")),
            )
        )

        assert not decision.blocks

    def test_a_reason_in_the_final_message_the_transcript_has_not_caught_up_to(
        self, transcript
    ):
        """Claude Code writes the transcript asynchronously and documents that
        it can lag. The final message arrives in the hook input itself, so a
        reason given there counts even when the file does not show it yet."""
        decision = decide(
            transcript(prompt(), assistant(edit("src/payments.py"))),
            last_assistant_message="Green. Probe skipped: no backend for this file.",
        )

        assert not decision.blocks

    def test_a_reason_given_before_the_edit_is_not_an_answer_for_it(self, transcript):
        decision = decide(
            transcript(
                prompt(),
                assistant(say("I will run the probe after this cycle.")),
                assistant(edit("src/payments.py")),
            )
        )

        assert decision.blocks


TURN_START = 1_800_000_000.0


class TestCodeWrittenThroughBashIsNotInvisible:
    """The first live run made every edit with `sed` and heredocs, and the
    hook, watching only the file-writing tools, saw an idle turn. Git is asked
    what the shell wrote. Nothing here parses a shell command."""

    BASH_EDIT = "sed -i '' 's/a/b/' src/payments.py"

    @staticmethod
    def _decide(transcript_path, written=("src/payments.py",), **payload):
        return cycle_gate_silence.decide(
            {"transcript_path": transcript_path, "cwd": "/repo", **payload},
            branch_of=lambda cwd: "tdd/partial-payments",
            root_of=lambda cwd: Path("/repo"),
            is_file=lambda path: True,
            written_since=lambda cwd, moment: (
                None if written is None else list(written)
            ),
            environ={},
        )

    def test_a_bash_only_edit_blocks(self, transcript):
        decision = self._decide(
            transcript(prompt_at(TURN_START), assistant(bash(self.BASH_EDIT)))
        )

        assert decision.blocks
        assert "src/payments.py" in decision.reason

    def test_a_probe_run_anywhere_in_the_turn_answers_it(self, transcript):
        """Git says that a file was written, not when. With no position to
        compare against, a probe on either side of the edit has to count."""
        decision = self._decide(
            transcript(
                prompt_at(TURN_START),
                assistant(bash(PROBE_COMMAND)),
                assistant(bash(self.BASH_EDIT)),
            )
        )

        assert not decision.blocks

    def test_a_mention_anywhere_in_the_turn_answers_it(self, transcript):
        decision = self._decide(
            transcript(
                prompt_at(TURN_START),
                assistant(say("No probe for this language.")),
                assistant(bash(self.BASH_EDIT)),
            )
        )

        assert not decision.blocks

    def test_a_mention_in_the_final_message_answers_it(self, transcript):
        decision = self._decide(
            transcript(prompt_at(TURN_START), assistant(bash(self.BASH_EDIT))),
            last_assistant_message="Green. Probe skipped: lizard is absent.",
        )

        assert not decision.blocks

    def test_a_clean_tree_passes_without_a_note(self, transcript):
        decision = self._decide(
            transcript(prompt_at(TURN_START), assistant(bash("git status"))),
            written=(),
        )

        assert not decision.blocks
        assert decision.note == ""

    def test_files_the_probe_cannot_measure_do_not_count(self, transcript):
        decision = self._decide(
            transcript(prompt_at(TURN_START), assistant(bash("date > NOTES.md"))),
            written=("NOTES.md",),
        )

        assert not decision.blocks

    def test_a_turn_that_ran_no_shell_is_not_charged_with_the_tree(self, transcript):
        """Someone else, the operator's editor included, wrote those files."""
        decision = self._decide(
            transcript(prompt_at(TURN_START), assistant(say("It splits a payment.")))
        )

        assert not decision.blocks

    def test_a_turn_that_dispatched_a_subagent_is_not_charged(self, transcript):
        """A subagent's edits are its own session's business, and git cannot
        say which of the two wrote a file."""
        dispatch = {"type": "tool_use", "id": "t", "name": "Agent", "input": {}}
        decision = self._decide(
            transcript(
                prompt_at(TURN_START), assistant(dispatch), assistant(bash("git log"))
            )
        )

        assert not decision.blocks

    def test_git_failing_passes_and_says_so(self, transcript):
        decision = self._decide(
            transcript(prompt_at(TURN_START), assistant(bash(self.BASH_EDIT))),
            written=None,
        )

        assert not decision.blocks
        assert "unverified" in decision.note

    @pytest.mark.parametrize("timestamp", [None, "yesterday", 7])
    def test_a_turn_with_no_readable_start_passes_and_says_so(
        self, transcript, timestamp
    ):
        """Without a start, a file left dirty last week looks like this turn's."""
        opening = {**prompt(), "timestamp": timestamp}
        decision = self._decide(transcript(opening, assistant(bash(self.BASH_EDIT))))

        assert not decision.blocks
        assert "unverified" in decision.note

    def test_it_never_blocks_the_same_stop_twice(self, transcript):
        decision = self._decide(
            transcript(prompt_at(TURN_START), assistant(bash(self.BASH_EDIT))),
            stop_hook_active=True,
        )

        assert not decision.blocks


class TestOutsideItsScopeItIsSilent:
    @pytest.mark.parametrize("branch", ["main", "feat/payments", "ship/x", None])
    def test_only_a_tdd_working_branch_is_in_scope(self, transcript, branch):
        """Verdict §2 scopes the rule to agent-written code under `/tdd`. The
        working branch `/tdd` opens is the cheapest honest signal of that."""
        decision = decide(
            transcript(prompt(), assistant(edit("src/payments.py"))), branch=branch
        )

        assert not decision.blocks

    @pytest.mark.parametrize(
        "path", ["README.md", "docs/spec.md", "pyproject.toml", "data/rates.json"]
    )
    def test_files_the_probe_cannot_measure_are_not_its_business(
        self, transcript, path
    ):
        decision = decide(transcript(prompt(), assistant(edit(path))))

        assert not decision.blocks

    def test_a_turn_that_edited_nothing(self, transcript):
        decision = decide(transcript(prompt(), assistant(say("Here is the plan."))))

        assert not decision.blocks

    def test_an_earlier_turns_silence_is_not_reopened(self, transcript):
        decision = decide(
            transcript(
                prompt(),
                assistant(edit("src/a.py")),
                prompt("thanks, what does that function do?"),
                assistant(say("It splits a payment.")),
            )
        )

        assert not decision.blocks

    def test_a_subagents_edits_are_its_own_sessions_business(self, transcript):
        decision = decide(
            transcript(prompt(), assistant(edit("src/payments.py"), isSidechain=True))
        )

        assert not decision.blocks

    @pytest.mark.parametrize("value", ["off", "OFF", "0", "false", "no"])
    def test_the_operator_can_switch_it_off(self, transcript, value):
        decision = decide(
            transcript(prompt(), assistant(edit("src/payments.py"))),
            environ={cycle_gate_silence.SWITCH: value},
        )

        assert not decision.blocks


class TestItCannotHoldASessionHostage:
    def test_it_blocks_a_stop_once_and_never_twice_in_a_row(self, transcript):
        """`stop_hook_active` is true when this stop is itself the result of a
        Stop hook's block. Whatever the agent did with the first block, the
        second attempt goes through: a wrong reading costs one extra step."""
        decision = decide(
            transcript(prompt(), assistant(edit("src/payments.py"))),
            stop_hook_active=True,
        )

        assert not decision.blocks


class TestItFailsOpenAndSaysSo:
    def test_no_transcript_path(self):
        decision = cycle_gate_silence.decide(
            {"cwd": "/repo"}, branch_of=lambda cwd: "tdd/x", environ={}
        )

        assert not decision.blocks
        assert "unverified" in decision.note

    def test_a_transcript_that_is_not_there(self, tmp_path):
        decision = decide(str(tmp_path / "gone.jsonl"))

        assert not decision.blocks
        assert "unverified" in decision.note

    def test_a_transcript_in_a_shape_it_does_not_recognise(self, tmp_path):
        """The format is the harness's to change. Lines that parse but carry
        none of the fields this hook reads must not be taken for an empty
        turn: an empty turn is a fact, an unreadable one is not."""
        path = tmp_path / "session.jsonl"
        path.write_text('{"kind": "turn", "items": []}\n{"kind": "turn"}\n')

        decision = decide(str(path))

        assert not decision.blocks
        assert "unverified" in decision.note

    def test_lines_that_are_not_json_are_skipped_not_fatal(self, tmp_path):
        path = tmp_path / "session.jsonl"
        path.write_text(
            "not json\n"
            + json.dumps(prompt())
            + "\n"
            + json.dumps(assistant(edit("src/payments.py")))
            + "\n"
        )

        assert decide(str(path)).blocks

    def test_a_readable_quiet_turn_carries_no_note(self, transcript):
        """Silence is the product, as in the SessionStart hook: a note on
        every stop is a note nobody reads."""
        decision = decide(transcript(prompt(), assistant(say("Done."))))

        assert decision.note == ""


def run_main(monkeypatch, capsys, stdin_text, branch="tdd/x"):
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin_text))
    monkeypatch.setattr(cycle_gate_silence, "current_branch", lambda cwd: branch)
    monkeypatch.delenv(cycle_gate_silence.SWITCH, raising=False)
    exit_code = cycle_gate_silence.main()
    return exit_code, capsys.readouterr()


class TestTheProcessContract:
    def test_a_block_is_a_decision_on_stdout_with_exit_zero(
        self, transcript, monkeypatch, capsys, tmp_path
    ):
        """Not exit code 2. Claude Code downgrades a Stop hook's exit 2 to a
        non-blocking error when stderr looks like a missing script, so the
        documented JSON decision is the form that cannot be misread."""
        (tmp_path / "a.py").write_text("x = 1\n")
        payload = {
            "transcript_path": transcript(prompt(), assistant(edit("a.py"))),
            "cwd": str(tmp_path),
        }

        exit_code, output = run_main(monkeypatch, capsys, json.dumps(payload))

        assert exit_code == 0
        decision = json.loads(output.out)
        assert decision["decision"] == "block"
        assert "complexity_probe.py" in decision["reason"]

    def test_a_pass_prints_nothing_on_stdout(self, transcript, monkeypatch, capsys):
        payload = {"transcript_path": transcript(prompt()), "cwd": "/repo"}

        exit_code, output = run_main(monkeypatch, capsys, json.dumps(payload))

        assert exit_code == 0
        assert output.out == ""

    @pytest.mark.parametrize("stdin_text", ["", "not json", "[]", '"a string"'])
    def test_unusable_input_passes(self, monkeypatch, capsys, stdin_text):
        exit_code, output = run_main(monkeypatch, capsys, stdin_text)

        assert exit_code == 0
        assert output.out == ""

    def test_a_crash_inside_the_hook_passes_and_is_reported(
        self, transcript, monkeypatch, capsys
    ):
        def explode(cwd):
            raise RuntimeError("boom")

        payload = {
            "transcript_path": transcript(prompt(), assistant(edit("src/a.py"))),
            "cwd": "/repo",
        }
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
        monkeypatch.setattr(cycle_gate_silence, "current_branch", explode)

        exit_code = cycle_gate_silence.main()
        output = capsys.readouterr()

        assert exit_code == 0
        assert output.out == ""
        assert "boom" in output.err


def run(*args, cwd):
    completed = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    assert completed.returncode == 0, f"{args} failed: {completed.stderr}"
    return completed.stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig-none"))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(tmp_path / "gitconfig-none"))
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")
    work = tmp_path / "work"
    work.mkdir()
    run("git", "init", "--initial-branch=main", cwd=work)
    (work / "README.md").write_text("seed\n")
    run("git", "add", "README.md", cwd=work)
    run("git", "commit", "-m", "seed", cwd=work)
    return work


class TestTheBranchIsReadFromGit:
    def test_a_tdd_branch(self, repo):
        run("git", "switch", "-c", "tdd/partial-payments", cwd=repo)

        assert cycle_gate_silence.current_branch(str(repo)) == "tdd/partial-payments"

    def test_not_a_repository(self, tmp_path):
        assert cycle_gate_silence.current_branch(str(tmp_path)) is None

    def test_a_directory_that_does_not_exist(self, tmp_path):
        assert cycle_gate_silence.current_branch(str(tmp_path / "gone")) is None


class TestWhatTheShellWroteIsReadFromGit:
    @pytest.fixture(autouse=True)
    def _seeded_long_ago(self, repo):
        os.utime(repo / "README.md", (0, 0))

    @staticmethod
    def _write(path, modified):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = 1\n")
        os.utime(path, (modified, modified))

    def test_untracked_and_modified_files_are_listed(self, repo):
        moment = time.time() - 60
        self._write(repo / "src" / "with space.py", moment + 30)
        self._write(repo / "README.md", moment + 30)

        written = cycle_gate_silence.files_written_since(str(repo), moment)

        assert sorted(written) == ["README.md", "src/with space.py"]

    def test_a_file_committed_during_the_turn_is_still_listed(self, repo):
        """Trial 1 committed before it stopped, so the tree was clean."""
        moment = time.time() - 60
        self._write(repo / "src" / "a.py", moment + 30)
        run("git", "add", "-A", cwd=repo)
        run("git", "commit", "-m", "green", cwd=repo)

        assert cycle_gate_silence.files_written_since(str(repo), moment) == ["src/a.py"]

    def test_a_file_left_dirty_by_an_earlier_turn_is_not(self, repo):
        """Otherwise a question asked over unfinished work gets blocked."""
        moment = time.time()
        self._write(repo / "src" / "a.py", moment - 3600)

        assert cycle_gate_silence.files_written_since(str(repo), moment) == []

    def test_a_deleted_file_has_nothing_to_measure(self, repo):
        (repo / "README.md").unlink()

        assert cycle_gate_silence.files_written_since(str(repo), 0) == []

    def test_older_commits_that_were_only_replayed_are_not(self, repo):
        """A rebase rewrites the committer date and the file, never the author
        date. The code is not this turn's work."""
        moment = time.time() - 60
        self._write(repo / "src" / "a.py", moment + 30)
        run("git", "add", "-A", cwd=repo)
        old = f"@{int(moment) - 86400} +0000"
        run("git", "commit", "-m", "last week", f"--date={old}", cwd=repo)

        assert cycle_gate_silence.files_written_since(str(repo), moment) == []

    def test_a_relative_diff_setting_does_not_hide_committed_files(self, repo):
        moment = time.time() - 60
        self._write(repo / "src" / "a.py", moment + 30)
        (repo / "docs").mkdir()
        run("git", "add", "-A", cwd=repo)
        run("git", "commit", "-m", "green", cwd=repo)
        run("git", "config", "diff.relative", "true", cwd=repo)

        written = cycle_gate_silence.files_written_since(str(repo / "docs"), moment)

        assert written == ["src/a.py"]

    def test_git_is_asked_without_taking_the_operators_index_lock(
        self, repo, monkeypatch
    ):
        environments = []
        real_run = subprocess.run

        def recording_run(*arguments, **options):
            environments.append(options.get("env") or {})
            return real_run(*arguments, **options)

        monkeypatch.setattr(cycle_gate_silence.subprocess, "run", recording_run)
        cycle_gate_silence.current_branch(str(repo))
        cycle_gate_silence.files_written_since(str(repo), 0)

        assert len(environments) == cycle_gate_silence.MOST_GIT_CALLS_PER_STOP
        assert {found.get("GIT_OPTIONAL_LOCKS") for found in environments} == {"0"}

    def test_paths_resolve_from_a_subdirectory(self, repo):
        moment = time.time() - 60
        self._write(repo / "src" / "a.py", moment + 30)

        written = cycle_gate_silence.files_written_since(str(repo / "src"), moment)

        assert written == ["src/a.py"]

    def test_not_a_repository(self, tmp_path):
        assert cycle_gate_silence.files_written_since(str(tmp_path), 0) is None


def declared_command():
    declaration = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    hooks = [
        hook
        for group in declaration["hooks"]["Stop"]
        for hook in group["hooks"]
        if "cycle_gate_silence.py" in hook["command"]
    ]
    assert len(hooks) == 1, hooks
    return hooks[0]


class TestTheShippedDeclaration:
    def test_it_goes_through_the_launcher_with_both_paths_quoted(self):
        command = declared_command()["command"]

        assert command.startswith('sh "${CLAUDE_PLUGIN_ROOT}/bin/mente-python"')
        assert '"${CLAUDE_PLUGIN_ROOT}/hooks/cycle_gate_silence.py"' in command

    def test_the_declared_timeout_mirrors_the_modules_own(self):
        assert declared_command()["timeout"] == cycle_gate_silence.HOOK_TIMEOUT_SECONDS
        assert (
            cycle_gate_silence.GIT_TIMEOUT_SECONDS
            * cycle_gate_silence.MOST_GIT_CALLS_PER_STOP
            < cycle_gate_silence.HOOK_TIMEOUT_SECONDS
        )

    @staticmethod
    def _stop_in(repo, transcript_path, environment=None):
        """Runs the declaration the way Claude Code does: through a shell."""
        payload = {
            "hook_event_name": "Stop",
            "cwd": str(repo),
            "transcript_path": transcript_path,
            "stop_hook_active": False,
        }
        inherited = {
            name: value
            for name, value in os.environ.items()
            if name != cycle_gate_silence.SWITCH
        }
        return subprocess.run(
            ["/bin/sh", "-c", declared_command()["command"]],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            cwd=repo,
            env={
                **inherited,
                "CLAUDE_PLUGIN_ROOT": str(PLUGIN_ROOT),
                **(environment or {}),
            },
        )

    def test_with_no_usable_python_it_is_silent(self, repo, transcript, tmp_path):
        """The launcher's diagnosis is right for a command someone typed. On
        every stop of every session it is noise about a check nobody asked for."""
        empty = tmp_path / "no-interpreters"
        empty.mkdir()
        (empty / "sh").symlink_to("/bin/sh")

        completed = self._stop_in(
            repo, transcript(prompt()), environment={"PATH": str(empty)}
        )

        assert (completed.returncode, completed.stdout, completed.stderr) == (0, "", "")

    @pytest.mark.parametrize("commits", [False, True], ids=["uncommitted", "committed"])
    def test_the_command_it_gives_measures_the_file_it_names(
        self, repo, transcript, commits
    ):
        run("git", "switch", "-c", "tdd/partial-payments", cwd=repo)
        source = repo / "with space"
        source.mkdir()
        (source / "pay.py").write_text("def pay(amount):\n    return amount\n")
        if commits:
            run("git", "add", "-A", cwd=repo)
            run("git", "commit", "-m", "green", cwd=repo)

        stopped = self._stop_in(
            repo,
            transcript(prompt_at(time.time() - 60), assistant(bash("make code"))),
        )
        reason = json.loads(stopped.stdout)["reason"]
        (command,) = [line for line in reason.splitlines() if "--gate" in line]
        measured = subprocess.run(
            ["/bin/sh", "-c", command], capture_output=True, text=True, cwd=source
        )

        assert "with space/pay.py" in reason
        assert "measured 1 function(s)" in measured.stdout, measured

    def test_the_session_start_hook_is_still_declared(self):
        declaration = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))

        assert "merged_branch.py" in json.dumps(declaration["hooks"]["SessionStart"])

    @pytest.mark.parametrize("tool_call", [edit("a.py"), bash("printf 'x = 1' > a.py")])
    def test_the_declared_command_blocks_a_silent_cycle_end_to_end(
        self, repo, transcript, tool_call
    ):
        run("git", "switch", "-c", "tdd/partial-payments", cwd=repo)
        (repo / "a.py").write_text("x = 1\n")

        completed = self._stop_in(
            repo, transcript(prompt_at(time.time() - 60), assistant(tool_call))
        )

        assert completed.returncode == 0, completed.stderr
        assert json.loads(completed.stdout)["decision"] == "block"
