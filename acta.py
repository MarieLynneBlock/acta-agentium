"""Acta: write a log that can be shared, and find everything that belongs to one id.

Read it from top to bottom: what may stay, the adapter for Homunculus, writing the shared
log, finding, the command line. No model is involved, and nothing leaves the computer.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path


def home():
    """Where the shared logs are kept: outside this repository, so that a new clone loses none."""
    return Path(os.environ.get("ACTA_HOME", Path.home() / ".bibliotheca" / "acta")).expanduser()


FORMAT = "acta-log-1"
RESULT_FORMAT = "acta-result-1"  # what --json prints: see the README
SOURCE_FORMAT = "homunculus-log-1"  # the log that the adapter can read


class ProblemError(Exception):
    """The log cannot be used, or the search cannot be done."""


# --- What may stay ----------------------------------------------------------

# The shared log is built from a list of what may stay, never from a list of what must go:
# what nobody thought of is then left out. These patterns are only a second fence, for
# the few short texts that do stay, such as a path.
HIDDEN = "[hidden]"
SECRETS = re.compile(
    r"""
    -----BEGIN\ .*                                              # a private key
    | \b(?:sk|pk|rk)[-_][A-Za-z0-9_-]{8,}                       # Anthropic, OpenAI, Stripe
    | \b(?:gh[a-z]_|github_pat_|glpat-|xox[a-z]-)[A-Za-z0-9_-]{8,}
    | \b(?:AKIA|ASIA)[A-Z0-9]{12,}                              # AWS
    | \bAIza[A-Za-z0-9_-]{20,}                                  # Google
    | \beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_.-]+                   # a JSON web token
    | ://[^/\s@]+@                                              # a password in a URL
    | (?:password|passwd|secret|token|api[-_]?key)\s*[=:]\s*\S+
    | (?=[A-Za-z]*[0-9])(?=[0-9]*[A-Za-z])[A-Za-z0-9]{32,}      # long, letters and digits
    """,
    re.VERBOSE | re.IGNORECASE,
)
HOME_FOLDER = re.compile(r"/(?:Users|home)/[^/]+")
MAX_NAME = 200


class LeaveOut(Exception):
    """This value is not of the kind that may stay."""


def number(value):
    if type(value) is not int:
        raise LeaveOut
    return value


def flag(value):
    if type(value) is not bool:
        raise LeaveOut
    return value


def name(value):
    """One short line, such as a path or the name of a tool, without what looks like a secret."""
    if not isinstance(value, str) or len(value) > MAX_NAME or not value.isprintable():
        raise LeaveOut
    return HOME_FOLDER.sub("~", SECRETS.sub(HIDDEN, value))


def names(value):
    if not isinstance(value, list):
        raise LeaveOut
    return [name(item) for item in value]


def matching(pattern):
    def rule(value):
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise LeaveOut
        return value
    return rule


time = matching(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)?")
revision = matching(r"sha256:[0-9a-f]{64}")


def counts(value):
    if not isinstance(value, dict):
        raise LeaveOut
    return {name(kind): number(count) for kind, count in value.items()}


def only(**rules):
    """An object of which only these fields stay. The others go without a trace."""
    def rule(value):
        if not isinstance(value, dict):
            raise LeaveOut
        kept, _ = sift(value, rules)
        return kept
    return rule


def sift(fields, rules):
    """Return the fields that may stay, and the names of those that may not."""
    kept, left = {}, []
    for field, value in fields.items():
        if field not in rules:
            left.append(field)
            continue
        try:
            kept[field] = None if value is None else rules[field](value)
        except LeaveOut:
            left.append(field)
    return kept, left


# --- The adapter for Homunculus ---------------------------------------------

# For each type of line: what may stay, and by which rule. A new field in the log of
# Homunculus is left out until it is added here.
EVERY_LINE = {"step": number, "time": time, "turn": number}
STAYS = {
    "start": {
        "runner": name, "revision": revision, "agent": name, "model": name, "tools": names,
        "unsupported": names, "max_turns": number, "budget": number,
        "gate": only(revision=revision), "review": flag, "continues": name,
    },
    "reply": {
        "model": name, "tool_calls": number, "stop": name, "tokens": counts, "purpose": name,
    },
    "tool_call": {"id": name, "tool": name, "input": only(path=name)},
    "tool_result": {
        "id": name, "ok": flag, "gate": only(decision=name, rule=name, answer=name),
    },
    "review": {"answer": name, "changed": names, "still_changed": names},
    "handover": {},
    "end": {"reason": name, "turns": number, "tokens": counts},
}
# Fields whose name may be shown when they are left out. The name of any other field
# could itself hold something, so those are only counted.
KNOWN = {
    "task", "message", "ignored", "text", "settings", "content", "note", "problem", "error",
    *EVERY_LINE, *(field for rules in STAYS.values() for field in rules),
}


def from_homunculus(file):
    """Read a log of Homunculus. Return the id of the work and the lines that may be shared."""
    lines = read_lines(file)
    if not lines:
        raise ProblemError(f"{file}: the log is empty")
    for number_, line in enumerate(lines, start=1):
        if not isinstance(line, dict) or not isinstance(line.get("type"), str):
            raise ProblemError(f"{file}: line {number_} has no type")
        if not isinstance(line.get("run"), str) or line["run"] != lines[0]["run"]:
            raise ProblemError(f"{file}: every line needs the same run, and line {number_} differs")
    if lines[0]["type"] != "start":
        raise ProblemError(f"{file}: the first line is not a start")
    if lines[0].get("format", SOURCE_FORMAT) != SOURCE_FORMAT:
        raise ProblemError(f"{file}: this is not a {SOURCE_FORMAT} log")
    work = lines[0]["run"]
    check_work(work)

    shared = []
    for line in lines:
        kind = line["type"] if line["type"] in STAYS else "other"
        fields = {field: value for field, value in line.items()
                  if field not in ("run", "type", "format")}
        kept, left = sift(fields, EVERY_LINE | STAYS.get(kind, {}))
        # An input always holds more than its path. Say so, without saying what.
        if kind == "tool_call" and isinstance(line.get("input"), dict) and set(line["input"]) - {"path"}:
            left.append("input")
        shown = sorted(field for field in left if field in KNOWN)
        shared.append({
            **({"format": FORMAT} if not shared else {}), "work": work, "type": kind, **kept,
            "left_out": shown, "left_out_unknown": len(left) - len(shown),
        })
    return work, shared


def read_lines(file):
    """Read one JSON object per line. A line ends at a newline and at nothing else."""
    try:
        text = Path(file).read_bytes().decode("utf-8")
        return [json.loads(line) for line in text.split("\n") if line.strip()]
    except (ValueError, RecursionError) as error:
        # Without the error itself: it can quote the log.
        raise ProblemError(f"{file}: not a log with one JSON object per line") from error


def check_work(work):
    """The id becomes the name of a file and stays in every line, so it must be a plain one."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", work) or SECRETS.search(work):
        raise ProblemError("the id of the run is not a plain name of letters, digits, `.`, `_` and `-`")


# --- Writing the shared log -------------------------------------------------


def write_log(source, out=None, replace=False):
    """Write the shared log of one run. Return the id, the file and the number of lines."""
    work, lines = from_homunculus(source)
    file = Path(out) if out else home() / "logs" / f"{work}.jsonl"
    data = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines).encode("utf-8")
    if file.exists() and file.read_bytes() != data:
        if file.resolve() == Path(source).resolve():
            raise ProblemError(f"{file} is the log itself, which Acta never changes")
        if not replace:
            raise ProblemError(f"{file} already exists and is different; --replace writes over it")
        if not is_shared_log(file):
            raise ProblemError(f"{file} is not a shared log, so it is not replaced")
    file.parent.mkdir(parents=True, exist_ok=True)
    # Write beside it and then swap, so that a crash never leaves half a log.
    draft = file.with_name(file.name + ".new")
    draft.write_bytes(data)
    os.replace(draft, file)
    return work, file, len(lines)


def is_shared_log(file):
    try:
        first = first_line(file)
    except ValueError:
        return False
    return isinstance(first, dict) and first.get("format") == FORMAT


# --- Finding ----------------------------------------------------------------

KINDS = ["log", "shared_log", "verdict", "letter", "receipt", "confession"]
HOMES = ["HOMUNCULUS_HOME", "PROBATIO_HOME", "CLAVIS_HOME", "LIBER_HOME", "ACTA_HOME"]
SKIPPED = {".git", ".venv", "node_modules", "__pycache__"}
# Acta knows a file by the format that it names, and not by the book that wrote it.
JSON_FORMATS = {"verdict-2": "verdict", "clavis-letter-2": "letter", "clavis-receipt-1": "receipt"}
CONFESSION = "liber-confession-4"
FAMILIES = ("verdict-", "clavis-letter-", "clavis-receipt-", "liber-confession-")


def default_places():
    """The home folder of the tools, and each folder that a tool was told to use instead."""
    places = [Path.home() / ".bibliotheca"]
    places += [Path(os.environ[name_]).expanduser() for name_ in HOMES if os.environ.get(name_)]
    return [place for place in places if place.is_dir()]


def find(work, places):
    """Return what belongs to this id, and the files that should be readable and are not."""
    found, unreadable, seen = {kind: [] for kind in KINDS}, [], set()
    for file in candidates(places):
        real = file.resolve()
        if real in seen:
            continue
        seen.add(real)
        try:
            known = identify(file)
        except (OSError, ValueError, RecursionError) as error:
            reason = str(error) if isinstance(error, UnknownVersion) else "it cannot be read"
            unreadable.append({"file": str(file), "reason": reason})
            continue
        if known and work in known[1]:
            kind, works, detail = known
            found[kind].append({"file": str(file), "detail": detail or None})
            if kind == "confession":
                found[kind][-1]["detail"] = "the run" if works[0] == work else "a retest"
    return found, unreadable


def candidates(places):
    for place in places:
        for folder, folders, files in os.walk(place):  # does not follow symlinks
            # `before` and `after` are what the agent worked on. A file there that looks like
            # a verdict was not written by a judge.
            scenes = {"before", "after"} if {"before", "after"} <= set(folders) else set()
            folders[:] = sorted(set(folders) - SKIPPED - scenes)
            for file in sorted(files):
                path = Path(folder) / file
                if path.suffix in (".jsonl", ".json", ".md") and path.is_file():
                    yield path


class UnknownVersion(ValueError):
    """A format of the loop, in a version that this code cannot read."""


def identify(file):
    """Return the kind, the ids and one detail, or None if it is not a file of the loop."""
    if file.suffix == ".jsonl":
        first = first_line(file)
        if not isinstance(first, dict):
            return None
        if first.get("format") == FORMAT:
            return "shared_log", [first.get("work")], None
        if "type" in first and "run" in first:
            return "log", [first["run"]], None
        return None

    if file.suffix == ".md":
        text = file.read_bytes().decode("utf-8", errors="replace")
        if "\n## Record\n" not in text or "liber-confession-" not in text:
            return None
        record = json.loads(text.rpartition("\n## Record\n")[2].partition("```json\n")[2].rpartition("\n```")[0])
        if check_version(record, [CONFESSION]) is None:
            return None
        return "confession", [record["work"], *(retest["work"] for retest in record["retests"])], None

    ours = file.name == "verdict.json" or file.name.endswith((".letter.json", ".receipt.json"))
    try:
        content = json.loads(file.read_bytes().decode("utf-8"))
    except (ValueError, RecursionError):
        if ours:
            raise
        return None
    version = check_version(content, JSON_FORMATS)
    if version is None:
        return None
    kind = JSON_FORMATS[version]
    if kind == "verdict":
        detail = f"{content.get('outcome')}, by {content.get('judge')}"
    elif kind == "letter":
        detail = f"from {content.get('from')} to {content.get('to')}"
    else:
        detail = f"opened by {content.get('opened_by')}"
    return kind, [content.get("work")], detail


def first_line(file):
    with Path(file).open("rb") as lines:
        return json.loads(lines.readline().decode("utf-8"))


def check_version(content, readable):
    """Return the format if Acta reads it, and None if the file is none of the loop's."""
    version = content.get("format") if isinstance(content, dict) else None
    if not isinstance(version, str) or not version.startswith(FAMILIES):
        return None
    if version not in readable:
        raise UnknownVersion(f"it is in a form that Acta does not read: {version}")
    return version


# --- The command line -------------------------------------------------------


def one_line(text):
    """Text from a file must not add a line, or move the cursor, in a terminal."""
    return "".join(char if char.isprintable() else "?" for char in " ".join(str(text).split()))


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Share a log, and find what belongs to one id.")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("write", help="write the shared log of one run")
    command.add_argument("log", type=Path, help="the log that Homunculus wrote")
    command.add_argument("--out", type=Path, help="the file to write (default: in the home folder)")
    command.add_argument("--replace", action="store_true", help="write over an older shared log")
    command = commands.add_parser("find", help="list the files that belong to one id")
    command.add_argument("work", help="the id that the loop gave the run")
    command.add_argument("--in", dest="places", type=Path, action="append",
                         help="look only here; repeat it for more (default: the home folders)")
    for command in commands.choices.values():
        command.add_argument("--json", action="store_true", help="print the result as JSON")
    options = parser.parse_args(arguments)

    # The same fields every time, so that a reader never has to guess.
    outcome = {
        "format": RESULT_FORMAT, "command": options.command, "result": "problem", "work": None,
        "shared_log": None, "lines": None, "found": None, "unreadable": None, "problem": None,
    }
    try:
        if options.command == "write":
            work, file, lines = write_log(options.log, options.out, options.replace)
            outcome |= {"result": "written", "work": work, "shared_log": str(file), "lines": lines}
        else:
            for place in options.places or []:
                if not place.is_dir():
                    raise ProblemError(f"{place} is not a folder")
            places = options.places or default_places()
            if not places:
                raise ProblemError("there is no folder to look in; name one with --in")
            found, unreadable = find(options.work, places)
            outcome |= {"result": "found" if any(found.values()) else "not_found",
                        "work": options.work, "found": found, "unreadable": unreadable}
    except (ProblemError, OSError) as error:
        outcome["problem"] = str(error)
        print(f"Problem: {one_line(error)}", file=sys.stderr)

    if options.json:
        print(json.dumps(outcome, indent=2, ensure_ascii=False))
    elif outcome["result"] == "written":
        print(f"Work: {work}")
        print(f"Shared log: {file} ({lines} lines)")
        print("Look through it before you share it: a path or a name can still say too much.")
    elif outcome["result"] != "problem":
        print(f"Work: {one_line(options.work)}")
        for kind in KINDS:
            print(f"{kind.replace('_', ' ').capitalize()}: {len(found[kind]) or 'none'}")
            for item in found[kind]:
                detail = f" ({one_line(item['detail'])})" if item["detail"] else ""
                print(f"  {one_line(item['file'])}{detail}")
        if unreadable:
            print(f"Not read, so they may belong here too: {len(unreadable)}")
            for item in unreadable:
                print(f"  {one_line(item['file'])}: {one_line(item['reason'])}")
    # 0: done. 2: refused, or it could not be done. A search that finds nothing is done too.
    return 2 if outcome["result"] == "problem" else 0


if __name__ == "__main__":
    sys.exit(main())
