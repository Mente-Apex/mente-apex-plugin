"""Stop hook: the cycle-gate's one blocking rule, enforced from outside.

The 2026-08-02 verdict design ruled that the complexity probe's numbers never
block and that silence does: code was written under `/tdd`, and the probe was
neither run nor explained. `scripts/complexity_probe.py` records why its own
`--gate` could never enforce the second half — a process cannot observe that
it was never started. This hook can. Claude Code runs it when the agent tries
to end its turn and hands it the session transcript.

It checks that an answer exists, never what the answer says. A probe run of
any status passes. One sentence that mentions the probe passes. Only saying
nothing sends the agent back, and what it is sent back to do is the thing the
`/tdd` skill already asks for in REFACTOR.

Everything this hook does not recognise is a pass with a line on stderr. The
transcript's shape belongs to the harness and can change under us; a guard
that blocks when it is confused is removed within the hour, and then there is
no guard. For the same reason it never blocks the same stop twice.

Stdlib only: the launcher may resolve to a bare system interpreter.
"""

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

# Mirrors `timeout` in hooks/hooks.json; tests/test_cycle_gate_silence_hook.py
# asserts the mirror and that the one subprocess this hook spawns finishes
# inside it.
HOOK_TIMEOUT_SECONDS = 10
GIT_TIMEOUT_SECONDS = 5

# Set to off, 0, false or no to disable the hook without uninstalling the
# plugin. Claude Code has no per-hook switch for a plugin's hooks.
SWITCH = "MENTE_APEX_CYCLE_GATE_HOOK"
_OFF_VALUES = frozenset({"off", "0", "false", "no"})

# The working branch `/tdd` opens (skills/tdd/SKILL.md, "Open a working branch
# before the first file edit"). The verdict scopes the rule to agent-written
# code under `/tdd`; this prefix is the cheapest honest signal of that.
WORKING_BRANCH_PREFIX = "tdd/"

PROBE_SCRIPT = "complexity_probe.py"
_FILE_WRITING_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})

# What lizard, the probe's only backend, can read. A file outside this set has
# no measurement to be silent about. Deliberately a list here rather than a
# question put to lizard: the hook must answer in milliseconds on every stop.
_MEASURABLE_SUFFIXES = frozenset(
    {
        ".c",
        ".cc",
        ".cpp",
        ".cs",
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

_ENTRY_TYPES = frozenset({"user", "assistant"})


@dataclass(frozen=True)
class Decision:
    blocks: bool = False
    reason: str = ""
    note: str = ""


def _passes(note: str = "") -> Decision:
    return Decision(note=note)


def _unverified(cause: str) -> Decision:
    return _passes(f"mente-apex cycle-gate: unverified, {cause}. The stop was allowed.")


def current_branch(cwd: str) -> str | None:
    """The checked-out branch, or None for anything else: no repository, a
    detached HEAD, git absent, git slow."""
    try:
        completed = subprocess.run(
            ["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except OSError, subprocess.SubprocessError:
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip() or None


def _read_entries(transcript_path: str) -> list[dict] | None:
    """The transcript's recognisable entries in order, or None when the file
    cannot be read or nothing in it has the shape this hook understands."""
    try:
        lines = Path(transcript_path).read_text(encoding="utf-8").splitlines()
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


def _starts_a_turn(entry: dict) -> bool:
    """A `user` entry a person caused. Tool results are recorded as `user`
    entries too, and reading one as a new turn would hide the edits before it."""
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    blocks = _blocks_of(entry)
    return bool(blocks) and all(block.get("type") != "tool_result" for block in blocks)


def _current_turn(entries: list[dict]) -> list[dict]:
    for index in range(len(entries) - 1, -1, -1):
        if _starts_a_turn(entries[index]):
            return entries[index + 1 :]
    return entries


def _measurable_edit(block: dict) -> str | None:
    if block.get("type") != "tool_use" or block.get("name") not in _FILE_WRITING_TOOLS:
        return None
    tool_input = block.get("input")
    if not isinstance(tool_input, dict):
        return None
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(path, str):
        return None
    return path if Path(path).suffix.lower() in _MEASURABLE_SUFFIXES else None


def _runs_the_probe(block: dict) -> bool:
    if block.get("type") != "tool_use" or block.get("name") != "Bash":
        return False
    tool_input = block.get("input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    return isinstance(command, str) and PROBE_SCRIPT in command


def _mentions_the_probe(text) -> bool:
    return isinstance(text, str) and "probe" in text.lower()


def _unanswered_edits(turn: list[dict]) -> list[str]:
    """Measurable files edited since the last answer — a probe run or a
    sentence about the probe — in the order they were first touched."""
    unanswered: list[str] = []
    for entry in turn:
        if entry.get("type") != "assistant" or entry.get("isSidechain"):
            continue
        for block in _blocks_of(entry):
            edited = _measurable_edit(block)
            if edited is not None:
                if edited not in unanswered:
                    unanswered.append(edited)
            elif _runs_the_probe(block) or (
                block.get("type") == "text" and _mentions_the_probe(block.get("text"))
            ):
                unanswered.clear()
    return unanswered


def _block_reason(paths: list[str]) -> str:
    listed = ", ".join(paths[:5]) + (" and others" if len(paths) > 5 else "")
    return (
        f"Cycle-gate: this turn edited {listed} and ended without a complexity "
        "measurement or a word about one. Run\n"
        '    sh "$CLAUDE_PLUGIN_ROOT/bin/mente-python" '
        f'"$CLAUDE_PLUGIN_ROOT/scripts/{PROBE_SCRIPT}" --scope working-tree --gate\n'
        "and report what it prints, or state in one line why there is no probe "
        "output (no probe for this language, tool absent, nothing measurable "
        "changed). Either is a complete answer and the numbers never block. "
        f"To disable this check set {SWITCH}=off."
    )


def decide(payload: dict, branch_of=current_branch, environ=None) -> Decision:
    environ = os.environ if environ is None else environ
    if str(environ.get(SWITCH, "")).strip().lower() in _OFF_VALUES:
        return _passes()
    if payload.get("stop_hook_active"):
        return _passes()
    branch = branch_of(payload.get("cwd") or ".")
    if not branch or not branch.startswith(WORKING_BRANCH_PREFIX):
        return _passes()

    transcript_path = payload.get("transcript_path")
    if not isinstance(transcript_path, str) or not transcript_path:
        return _unverified("the hook input names no transcript")
    entries = _read_entries(transcript_path)
    if entries is None:
        return _unverified("the transcript is missing or in a shape not recognised")

    unanswered = _unanswered_edits(_current_turn(entries))
    if not unanswered:
        return _passes()
    # The transcript is written asynchronously and can lag the conversation;
    # the final message arrives in the input itself, so it is read from there.
    if _mentions_the_probe(payload.get("last_assistant_message")):
        return _passes()
    return Decision(blocks=True, reason=_block_reason(unanswered))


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
