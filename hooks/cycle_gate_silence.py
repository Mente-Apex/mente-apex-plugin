"""Stop hook: the cycle-gate's one blocking rule, enforced from outside.

The 2026-08-02 verdict design ruled that the complexity probe's numbers never
block and that silence does: code was written under `/tdd`, and the probe was
neither run nor explained. `scripts/complexity_probe.py` records why its own
`--gate` could never enforce the second half — a process cannot observe that
it was never started. This hook can. Claude Code runs it when the agent tries
to end its turn and hands it the session transcript.

It checks that an answer exists, never what the answer says. A probe run of
any status passes. One sentence about the probe passes. Only saying
nothing sends the agent back, and what it is sent back to do is the thing the
`/tdd` skill already asks for in REFACTOR.

An agent can also write code through the shell, where no file-writing tool
call shows it. When a turn has none, the hook asks git which files were written
since the turn began, rather than guess at what a shell command did. Git knows
what changed, not who changed it: a file the operator saves in an editor during
such a turn, or brings back with `git stash pop`, is counted too. The message
says "changed during this turn" for that reason, and the cost is one sentence.

Known ways it lets silence through: a message the operator queues while the agent
is working starts a new turn, so edits before it are forgotten; so does a
compaction summary the harness does not mark as one. A shell task that never
ends, a dev server say, keeps the session "waiting" and the hook quiet. Shell
edits in a turn that also used a file-writing tool are not looked for.

Everything this hook does not recognise is a pass with a line on stderr. The
transcript's shape belongs to the harness and can change under us; a guard
that blocks when it is confused is removed within the hour, and then there is
no guard. For the same reason it never blocks the same stop twice.

Stdlib only: the launcher may resolve to a bare system interpreter.
"""

import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# Mirrors `timeout` in hooks/hooks.json; tests/test_cycle_gate_silence_hook.py
# asserts the mirror and that every git call one stop can make finishes inside
# it: the branch, the working tree, the turn's commits.
HOOK_TIMEOUT_SECONDS = 10
GIT_TIMEOUT_SECONDS = 3
MOST_GIT_CALLS_PER_STOP = 3

# Set to off, 0, false or no to disable the hook without uninstalling the
# plugin. Claude Code has no per-hook switch for a plugin's hooks.
SWITCH = "MENTE_APEX_CYCLE_GATE_HOOK"
_OFF_VALUES = frozenset({"off", "0", "false", "no"})

# The working branch `/tdd` opens (skills/tdd/SKILL.md, "Open a working branch
# before the first file edit"). The verdict scopes the rule to agent-written
# code under `/tdd`; this prefix is the cheapest honest signal of that.
WORKING_BRANCH_PREFIX = "tdd/"

PROBE_SCRIPT = "complexity_probe.py"

# Claude Code sets $CLAUDE_PLUGIN_ROOT for hooks, not for the agent's shell, so
# the command this hook hands over spells its paths out.
PLUGIN_ROOT = Path(__file__).resolve().parents[1]
_FILE_WRITING_TOOLS = frozenset({"Edit", "Write", "MultiEdit"})
_SHELL_TOOL = "Bash"
_SUBAGENT_TOOLS = frozenset({"Agent", "Task"})

# The common languages among those lizard, the probe's only backend, can read.
# A file outside this set has no measurement to be silent about. Deliberately a
# list here rather than a question put to lizard: the hook must answer in
# milliseconds on every stop.
_MEASURABLE_SUFFIXES = frozenset(
    {
        ".c",
        ".cc",
        ".cjs",
        ".cpp",
        ".cs",
        ".cxx",
        ".go",
        ".h",
        ".hpp",
        ".java",
        ".js",
        ".jsx",
        ".kt",
        ".kts",
        ".lua",
        ".m",
        ".mjs",
        ".mm",
        ".php",
        ".py",
        ".rb",
        ".rs",
        ".scala",
        ".swift",
        ".ts",
        ".tsx",
    }
)

# The script handed to something that runs it: the launcher, a Python, `uv run`,
# or a variable that may hold any of them. `ls` and `cat` of it are not runs. A
# pattern rather than a shell parser, which gives up on the first apostrophe.
_PROBE_RUN = re.compile(
    r"""(?:mente-python|\bpython[\d.]*|\buv\s+run|\$\{?\w+\}?)["']?  # the runner
        (?:\s+-[\w-]+)*\s+                                         # its options
        (?:"(?:[^"]*/)?|'(?:[^']*/)?|(?:[^\s"']*/)?)               # the directory
    """ + re.escape(PROBE_SCRIPT),
    re.VERBOSE,
)

# "Probe" is also a Kubernetes word. A sentence counts when it names this probe
# in full, or says of a probe what one would say of this one.
_NAMES_THE_PROBE = re.compile(r"complexity[\s_-]*probe", re.IGNORECASE)
_SAYS_PROBE = re.compile(r"\bprobe\b", re.IGNORECASE)
_SAYS_WHAT_BECAME_OF_IT = re.compile(
    r"\b(?:no|not|nothing|cannot|without|skip\w*|ran|run|running|unverified"
    r"|unavailable|absent|degraded|measur\w*|lizard|complexity)\b|n['\u2019]t\b",
    re.IGNORECASE,
)
_SENTENCE_END = re.compile(r"[.!?](?:\s|$)|\n")

_ENTRY_TYPES = frozenset({"user", "assistant"})


@dataclass(frozen=True)
class Turn:
    """What happened since a person last spoke, and when they did."""

    began_at: float | None
    entries: list[dict]


@dataclass(frozen=True)
class Decision:
    blocks: bool = False
    reason: str = ""
    note: str = ""


def _passes(note: str = "") -> Decision:
    return Decision(note=note)


def _unverified(cause: str) -> Decision:
    return _passes(f"mente-apex cycle-gate: unverified, {cause}. The stop was allowed.")


def _git(cwd: str, *arguments: str) -> str | None:
    """Git's output, or None for anything that is not an answer: no
    repository, git absent, git slow."""
    try:
        completed = subprocess.run(
            ["git", *arguments],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SECONDS,
            # `git status` otherwise rewrites the index, and can collide with
            # whatever git command the operator is running.
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
        )
    except OSError, ValueError, subprocess.SubprocessError:
        return None
    return completed.stdout if completed.returncode == 0 else None


def current_branch(cwd: str) -> str | None:
    """The checked-out branch, or None, a detached HEAD included."""
    name = _git(cwd, "symbolic-ref", "--quiet", "--short", "HEAD")
    return (name or "").strip() or None


def repository_root(cwd: str) -> Path | None:
    """Found without a git call, which would cost a share of the timeout."""
    start = Path(cwd).resolve()
    for directory in (start, *start.parents):
        if (directory / ".git").exists():
            return directory
    return None


def _modified_since(path: Path, moment: float) -> bool:
    try:
        return path.stat().st_mtime >= moment
    except OSError:
        return False


# Opens each commit's record in the log below. A path cannot start with it by
# accident, and git prints it from the escape in the format.
_COMMIT_MARK = "\x02"


def _committed_since(cwd: str, moment: float) -> list[str] | None:
    """Files in commits authored since `moment`. A rebase or cherry-pick gives
    old work a new committer date and leaves the author date alone, so the
    author date is the one that says whose turn wrote it."""
    log = _git(
        cwd,
        "log",
        f"--since=@{int(moment)}",
        "--format=%x02%at",
        "--name-only",
        "--no-relative",
        "-z",
    )
    if log is None:
        return None
    names: list[str] = []
    for commit in log.split(_COMMIT_MARK)[1:]:
        authored_at, *files = commit.split("\0")
        if int(authored_at) >= int(moment):
            names.extend(name.strip("\n") for name in files)
    return names


def files_written_since(cwd: str, moment: float) -> list[str] | None:
    """Files git sees as changed, uncommitted or committed since `moment`,
    whose content was also written since then. None when git cannot answer.

    The modification time is what separates this turn's work from files an
    earlier turn left dirty.
    """
    root = repository_root(cwd)
    if root is None:
        return None
    status = _git(
        cwd, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all"
    )
    committed = _committed_since(cwd, moment)
    if status is None or committed is None:
        return None
    # A status record is two state letters, a space, then the path.
    uncommitted = [record[3:] for record in status.split("\0") if record]
    candidates = dict.fromkeys(uncommitted + committed)
    return [
        name for name in candidates if name and _modified_since(root / name, moment)
    ]


def _read_entries(transcript_path: str) -> list[dict] | None:
    """The transcript's recognisable entries in order, or None when the file
    cannot be read or nothing in it has the shape this hook understands."""
    try:
        # Not `splitlines`, which also splits on characters JSON leaves bare.
        lines = Path(transcript_path).read_text(encoding="utf-8").split("\n")
    except OSError, UnicodeDecodeError:
        return None
    entries = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("type") in _ENTRY_TYPES:
            entries.append(entry)
    return entries or None


def _blocks_of(entry: dict) -> list[dict]:
    message = entry.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict)]


def _is_the_harness_speaking(entry: dict, blocks: list[dict]) -> bool:
    if any(entry.get(mark) for mark in ("isMeta", "isCompactSummary", "isSidechain")):
        return True
    origin = entry.get("origin")
    # The origin alone does not settle it: a project session delivers the
    # operator's own messages under the same one.
    return (
        isinstance(origin, dict)
        and origin.get("kind") == "task-notification"
        and any("<task-notification>" in str(block.get("text")) for block in blocks)
    )


def _starts_a_turn(entry: dict) -> bool:
    """A `user` entry a person caused. Tool results, background-task notices and
    compaction summaries are recorded as `user` entries too, and reading one as
    a new turn would hide the edits before it."""
    if entry.get("type") != "user":
        return False
    blocks = _blocks_of(entry)
    if _is_the_harness_speaking(entry, blocks):
        return False
    return bool(blocks) and all(block.get("type") != "tool_result" for block in blocks)


def _moment_of(entry: dict) -> float | None:
    timestamp = entry.get("timestamp")
    if not isinstance(timestamp, str):
        return None
    try:
        return datetime.fromisoformat(timestamp).timestamp()
    except ValueError, OverflowError, OSError:
        return None


def _current_turn(entries: list[dict]) -> Turn:
    for index in range(len(entries) - 1, -1, -1):
        if _starts_a_turn(entries[index]):
            return Turn(_moment_of(entries[index]), entries[index + 1 :])
    return Turn(None, entries)


def _failed_calls(turn: Turn) -> set[str]:
    """Tool calls that did not happen: rejected by the operator, or an error."""
    return {
        block.get("tool_use_id")
        for entry in turn.entries
        for block in _blocks_of(entry)
        if block.get("type") == "tool_result" and block.get("is_error") is True
    }


def _agent_blocks(turn: Turn) -> list[dict]:
    """The main agent's own blocks in order; a subagent's are left out, and so
    are its file edits that failed."""
    failed = _failed_calls(turn)
    return [
        block
        for entry in turn.entries
        if entry.get("type") == "assistant" and not entry.get("isSidechain")
        for block in _blocks_of(entry)
        if block.get("name") not in _FILE_WRITING_TOOLS or block.get("id") not in failed
    ]


def _is_measurable(path: Path) -> bool:
    return path.suffix.lower() in _MEASURABLE_SUFFIXES


def _edited_path(block: dict) -> str | None:
    if block.get("type") != "tool_use" or block.get("name") not in _FILE_WRITING_TOOLS:
        return None
    tool_input = block.get("input")
    if not isinstance(tool_input, dict):
        return None
    path = tool_input.get("file_path")
    return path if isinstance(path, str) and path else None


def _runs_the_probe(block: dict) -> bool:
    if block.get("type") != "tool_use" or block.get("name") != _SHELL_TOOL:
        return False
    tool_input = block.get("input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    return isinstance(command, str) and bool(_PROBE_RUN.search(command))


def _mentions_the_probe(text) -> bool:
    if not isinstance(text, str):
        return False
    return bool(_NAMES_THE_PROBE.search(text)) or any(
        _SAYS_PROBE.search(sentence) and _SAYS_WHAT_BECAME_OF_IT.search(sentence)
        for sentence in _SENTENCE_END.split(text)
    )


def _answers(block: dict) -> bool:
    return _runs_the_probe(block) or (
        block.get("type") == "text" and _mentions_the_probe(block.get("text"))
    )


def _unanswered_edits(
    blocks: list[dict], measurable: Callable[[str], Path | None]
) -> list[Path]:
    """Measurable files edited since the last answer — a probe run or a
    sentence about the probe — in the order they were first touched."""
    unanswered: list[Path] = []
    for block in blocks:
        edited = _edited_path(block)
        if edited is not None:
            file = measurable(edited)
            if file is not None and file not in unanswered:
                unanswered.append(file)
        elif _answers(block):
            unanswered.clear()
    return unanswered


def _may_have_written_through_the_shell(blocks: list[dict]) -> bool:
    """Whether what git reports could be this agent's work, unanswered. An
    answer anywhere counts, since git gives an edit no position in the turn.
    A turn that dispatched a subagent is let through: git cannot say which of
    the two wrote a file."""
    tools = {block.get("name") for block in blocks if block.get("type") == "tool_use"}
    return (
        _SHELL_TOOL in tools
        and not tools & _SUBAGENT_TOOLS
        and not any(_answers(block) for block in blocks)
    )


def _block_reason(files: list[Path], root: Path) -> str:
    paths = [str(file.relative_to(root)) for file in files]
    listed = ", ".join(paths[:5]) + (" and others" if len(paths) > 5 else "")
    launcher = shlex.quote(str(PLUGIN_ROOT / "bin" / "mente-python"))
    probe = shlex.quote(str(PLUGIN_ROOT / "scripts" / PROBE_SCRIPT))
    # The files by name, not a scope: `working-tree` misses what the turn
    # committed, `merge-base` misses what it did not.
    targets = " ".join(shlex.quote(str(file)) for file in files)
    return (
        f"Cycle-gate: {listed} changed during this turn, and it ended without a "
        "complexity measurement or a word about one. Run\n"
        f"    sh {launcher} {probe} --gate {targets}\n"
        "and report what it prints, or state in one line why there is no probe "
        "output (no probe for this language, tool absent, not your change). Either is a complete answer and the numbers never block. "
        f"To disable this check set {SWITCH}=off."
    )


def decide(
    payload: dict,
    branch_of=current_branch,
    root_of=repository_root,
    written_since=files_written_since,
    is_file=Path.is_file,
    environ=None,
) -> Decision:
    environ = os.environ if environ is None else environ
    if str(environ.get(SWITCH, "")).strip().lower() in _OFF_VALUES:
        return _passes()
    if payload.get("stop_hook_active"):
        return _passes()
    if payload.get("background_tasks"):
        # Paused, not done: Claude Code lists only tasks still in flight, and
        # the stop after the last of them comes back here.
        return _passes()
    cwd = payload.get("cwd") or "."
    branch = branch_of(cwd)
    if not branch or not branch.startswith(WORKING_BRANCH_PREFIX):
        return _passes()

    transcript_path = payload.get("transcript_path")
    if not isinstance(transcript_path, str) or not transcript_path:
        return _unverified("the hook input names no transcript")
    entries = _read_entries(transcript_path)
    if entries is None:
        return _unverified("the transcript is missing or in a shape not recognised")

    # The transcript is written asynchronously and can lag the conversation;
    # the final message arrives in the input itself, so it is read from there.
    if _mentions_the_probe(payload.get("last_assistant_message")):
        return _passes()

    root = root_of(cwd) or Path(cwd).resolve()

    def measurable(path: str, base: Path = Path(cwd)) -> Path | None:
        """The file, when it is one this repository's branch can answer for."""
        file = (base / path).resolve()
        belongs = file.is_relative_to(root) and _is_measurable(file) and is_file(file)
        return file if belongs else None

    turn = _current_turn(entries)
    blocks = _agent_blocks(turn)
    edited = [path for path in map(_edited_path, blocks) if path is not None]
    if any(measurable(path) is not None for path in edited):
        unanswered = _unanswered_edits(blocks, measurable)
    elif _may_have_written_through_the_shell(blocks):
        if turn.began_at is None:
            return _unverified("the turn's start time is missing or not recognised")
        written = written_since(cwd, turn.began_at)
        if written is None:
            return _unverified("git could not say which files this turn wrote")
        files = [measurable(path, base=root) for path in written]
        unanswered = [file for file in files if file is not None]
    else:
        return _passes()

    if not unanswered:
        return _passes()
    return Decision(blocks=True, reason=_block_reason(unanswered, root))


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read())
        if not isinstance(payload, dict):
            return 0
        decision = decide(payload, branch_of=current_branch)
    except Exception as error:  # noqa: BLE001 - failing open is the contract
        print(f"mente-apex cycle-gate: unverified, {error!r}.", file=sys.stderr)
        return 0
    if decision.note:
        print(decision.note, file=sys.stderr)
    if decision.blocks:
        # A JSON decision with exit 0, not exit 2: Claude Code treats a Stop
        # hook's exit 2 as non-blocking when stderr resembles a missing script.
        print(json.dumps({"decision": "block", "reason": decision.reason}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
