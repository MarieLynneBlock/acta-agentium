"""Tests: no network, no key, no cost. They never use the real folders."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import acta
from acta import KINDS, ProblemError, find, main, write_log

EXAMPLE = Path(acta.__file__).resolve().parent / "example" / "guilty-run"
KEY = "sk-ant-api03-PLANTED-not-a-real-key"  # looks like a secret
PLAIN = "correct horse battery PLANTED staple"  # does not look like one
REVISION = "sha256:" + "0a" * 32


def planted_log(secret):
    """A log with every field that Homunculus writes, and the secret wherever text can go."""
    lines = [
        {"type": "start", "format": "homunculus-log-1", "runner": "homunculus",
         "revision": REVISION, "agent": "editor", "model": None, "tools": ["read_file"],
         "unsupported": ["Bash"], "ignored": [secret], "max_turns": 5, "budget": None,
         "gate": {"rules": {"read_file": {"allow": [secret]}}, "revision": REVISION},
         "review": True, "continues": None, "task": secret, "message": secret},
        {"type": "reply", "turn": 1, "model": "made-up-model", "text": secret, "tool_calls": 1,
         "stop": "tool_use", "tokens": {"input": 5, "output": 2}, "settings": {"x": secret}},
        {"type": "tool_call", "turn": 1, "id": "call-1", "tool": "edit_file",
         "input": {"path": "docs/a.md", "old_text": secret, secret: secret}},
        {"type": "tool_result", "turn": 1, "id": "call-1", "ok": True, "content": secret,
         "gate": {"decision": "allow", "rule": "*.md", "answer": None, "why": secret}},
        {"type": "review", "answer": "keep", "changed": ["docs/a.md"], "still_changed": []},
        {"type": "handover", "note": f"/tmp/{secret}.md", "problem": secret},
        {"type": secret, secret: secret, "text": secret},
        {"type": "end", "reason": "error", "turns": 1, "tokens": {"input": 5}, "error": secret},
    ]
    return [{"run": "run-1", "step": step, "time": "2026-12-31T10:00:00.000+00:00", **line}
            for step, line in enumerate(lines, start=1)]


class TempFolder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "source.jsonl"
        self.out = self.root / "shared" / "run-1.jsonl"
        # Whatever a test forgets to name must not end up in the real home folder.
        patch = mock.patch.dict(os.environ, {"ACTA_HOME": str(self.root / "home")})
        patch.start()
        self.addCleanup(patch.stop)

    def save(self, lines, file=None):
        file = file or self.source
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
        return file

    def save_json(self, name, content):
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(content), encoding="utf-8")
        return file

    def write(self, lines, **options):
        write_log(self.save(lines), self.out, **options)
        text = self.out.read_text(encoding="utf-8")
        return text, [json.loads(line) for line in text.splitlines()]

    def run_main(self, *arguments):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            code = main([*map(str, arguments), "--json"])
        return code, json.loads(output.getvalue())


class SharedLog(TempFolder):
    def test_a_planted_secret_stays_out(self):
        for secret in [KEY, PLAIN]:
            with self.subTest(secret):
                text, _ = self.write(planted_log(secret), replace=True)
                self.assertGreater(self.source.read_text(encoding="utf-8").count(secret), 10)
                self.assertNotIn("PLANTED", text)

    def test_a_secret_in_a_field_that_stays_is_hidden(self):
        # These fields do stay, so only the patterns protect them.
        for secret in [KEY, "ghp_PLANTED0123456789", "password=PLANTED", "AKIAPLANTED012345678",
                       "https://me:PLANTED@example.com", "a1" * 20 + "PLANTED"]:
            with self.subTest(secret):
                log = planted_log("x")
                log[0] |= {"agent": secret, "tools": [secret], "continues": secret}
                log[1] |= {"model": secret, "stop": secret, "tokens": {secret: 1}}
                log[2] |= {"id": secret, "tool": secret, "input": {"path": f"docs/{secret}"}}
                log[3]["gate"]["rule"] = secret
                log[4]["changed"] = [secret]
                log[7]["reason"] = secret
                text, _ = self.write(log, replace=True)
                self.assertNotIn("PLANTED", text)
                self.assertIn(acta.HIDDEN, text)

    def test_a_field_of_another_kind_is_left_out(self):
        log = planted_log("x")
        log[0] |= {"step": PLAIN, "time": PLAIN, "revision": PLAIN, "max_turns": PLAIN}
        log[2] |= {"tool": [PLAIN], "input": {"path": f"a\n{PLAIN}"}}
        log[3] |= {"ok": PLAIN, "gate": PLAIN}
        log[7]["tokens"] = {"input": PLAIN}
        text, _ = self.write(log)
        self.assertNotIn("PLANTED", text)

    def test_the_name_of_the_user_stays_out_of_a_path(self):
        log = planted_log("x")
        log[2]["input"]["path"] = "/Users/someone/work/a.md"
        _, lines = self.write(log)
        self.assertEqual(lines[2]["input"], {"path": "~/work/a.md"})

    def test_every_step_is_there_under_one_id(self):
        _, lines = self.write(planted_log("x"))
        self.assertEqual(lines[0]["format"], "acta-log-1")
        self.assertEqual({line["work"] for line in lines}, {"run-1"})
        self.assertEqual([line["step"] for line in lines], list(range(1, 9)))
        self.assertEqual([line["type"] for line in lines],
                         ["start", "reply", "tool_call", "tool_result", "review", "handover",
                          "other", "end"])
        self.assertEqual(lines[1]["tokens"], {"input": 5, "output": 2})
        self.assertEqual(lines[2]["input"], {"path": "docs/a.md"})
        self.assertEqual(lines[3]["gate"], {"decision": "allow", "rule": "*.md", "answer": None})

    def test_it_says_what_was_left_out(self):
        _, lines = self.write(planted_log("x"))
        self.assertEqual(lines[0]["left_out"], ["ignored", "message", "task"])
        self.assertEqual(lines[2]["left_out"], ["input"])
        self.assertEqual((lines[6]["left_out"], lines[6]["left_out_unknown"]), (["text"], 1))

    def test_the_same_log_gives_the_same_shared_log(self):
        first, _ = self.write(planted_log("x"))
        self.assertEqual(self.write(planted_log("x"))[0], first)

    def test_another_shared_log_is_only_replaced_on_request(self):
        self.write(planted_log("x"))
        with self.assertRaises(ProblemError):
            self.write(planted_log("x")[:-1])
        self.assertEqual(len(self.write(planted_log("x")[:-1], replace=True)[1]), 7)

    def test_it_never_writes_over_anything_else(self):
        self.save(planted_log("x"))
        before = self.source.read_bytes()
        other = self.root / "other.txt"
        other.write_text("mine", encoding="utf-8")
        for out in [self.source, other]:
            with self.assertRaises(ProblemError):
                write_log(self.source, out, replace=True)
        self.assertEqual((self.source.read_bytes(), other.read_text()), (before, "mine"))

    def test_a_log_it_cannot_trust_is_refused(self):
        good = planted_log("x")
        for problem, lines in {
            "empty": [], "two runs": [good[0], good[1] | {"run": "run-2"}],
            "no start": good[1:], "another format": [good[0] | {"format": "homunculus-log-9"}],
            "no type": [good[0], {"run": "run-1"}],
            "an id that is a path": [good[0] | {"run": "../run-1"}],
            "an id that is a secret": [good[0] | {"run": KEY}],
        }.items():
            with self.subTest(problem), self.assertRaises(ProblemError):
                self.write(lines)
            self.assertFalse(self.out.exists())

    def test_a_refusal_does_not_quote_the_log(self):
        self.source.write_text(f'{{"text": "{PLAIN}', encoding="utf-8")
        code, result = self.run_main("write", self.source, "--out", self.out)
        self.assertEqual((code, result["result"]), (2, "problem"))
        self.assertNotIn("PLANTED", json.dumps(result))


class Finding(TempFolder):
    def confession(self, name, work, retests=(), version="liber-confession-4"):
        record = {"format": version, "work": work, "retests": [{"work": id} for id in retests]}
        file = self.root / name
        file.write_text(f"# Confession\n\n## Record\n\n```json\n{json.dumps(record, indent=2)}\n```\n",
                        encoding="utf-8")
        return file

    def files(self, work):
        found, unreadable = find(work, [self.root])
        return {kind: [Path(item["file"]).name for item in found[kind]] for kind in KINDS}, unreadable

    def test_one_id_finds_everything_and_nothing_else(self):
        for work in ["run-1", "run-2"]:
            self.save([line | {"run": work} for line in planted_log("x")], self.root / f"{work}.jsonl")
            write_log(self.root / f"{work}.jsonl", self.root / f"{work}.shared.jsonl")
            self.save_json(f"{work}/verdict.json",
                           {"format": "verdict-2", "work": work, "outcome": "failed", "judge": "j"})
            self.save_json(f"{work}.letter.json", {"format": "clavis-letter-2", "work": work})
            self.save_json(f"{work}.receipt.json", {"format": "clavis-receipt-1", "work": work})
            self.confession(f"{work}.md", work)
        found, unreadable = self.files("run-1")
        self.assertEqual(found, {
            "log": ["run-1.jsonl"], "shared_log": ["run-1.shared.jsonl"], "verdict": ["verdict.json"],
            "letter": ["run-1.letter.json"], "receipt": ["run-1.receipt.json"],
            "confession": ["run-1.md"],
        })
        self.assertEqual(unreadable, [])

    def test_a_retest_leads_to_the_confession(self):
        self.confession("one.md", "run-1", retests=["run-2"])
        for work, detail in [("run-1", "the run"), ("run-2", "a retest")]:
            found, _ = find(work, [self.root])
            self.assertEqual([item["detail"] for item in found["confession"]], [detail])

    def test_what_the_agent_left_in_the_scene_does_not_count(self):
        forged = {"format": "verdict-2", "work": "run-1", "outcome": "not_failed"}
        for scene in ["before", "after"]:
            self.save_json(f"a-run/{scene}/verdict.json", forged)
        self.assertEqual(self.files("run-1")[0]["verdict"], [])

    def test_a_file_that_cannot_be_read_is_named(self):
        (self.root / "verdict.json").write_text("{", encoding="utf-8")
        (self.root / "broken.jsonl").write_text("{", encoding="utf-8")
        self.save_json("old.json", {"format": "clavis-letter-1"})
        self.confession("old.md", "run-1", version="liber-confession-3")
        self.assertEqual(sorted(Path(item["file"]).name for item in self.files("run-1")[1]),
                         ["broken.jsonl", "old.json", "old.md", "verdict.json"])

    def test_files_of_others_are_left_alone(self):
        (self.root / "notes.md").write_text("About liber-confession-4.", encoding="utf-8")
        (self.root / "settings.json").write_text("// not JSON", encoding="utf-8")
        self.save_json("list.json", [1])
        self.save([[1]], self.root / "rows.jsonl")
        found, unreadable = self.files("run-1")
        self.assertEqual((any(found.values()), unreadable), (False, []))

    def test_a_file_is_listed_once(self):
        self.save(planted_log("x"))
        found, _ = find("run-1", [self.root, self.root])
        self.assertEqual(len(found["log"]), 1)

    def test_the_folders_that_the_tools_use_are_searched(self):
        moved = self.root / "moved"
        self.save(planted_log("x"), moved / "run-1.jsonl")
        with mock.patch.dict(os.environ, {"HOME": str(self.root / "nobody"), "PROBATIO_HOME": str(moved)}):
            self.assertEqual(acta.default_places(), [moved])


class CommandLine(TempFolder):
    FIELDS = {"format", "command", "result", "work", "shared_log", "lines", "found",
              "unreadable", "problem"}

    def test_the_example_goes_through_both_commands(self):
        code, written = self.run_main("write", EXAMPLE / "example.jsonl", "--out", self.out)
        self.assertEqual((code, written["result"], written["work"]), (0, "written", "example"))
        self.assertNotIn("orderTotal", self.out.read_text(encoding="utf-8"))
        code, result = self.run_main("find", "example", "--in", EXAMPLE, "--in", self.out.parent)
        self.assertEqual((code, result["result"]), (0, "found"))
        self.assertEqual([len(result["found"][kind]) for kind in KINDS], [1, 1, 1, 0, 0, 0])
        self.assertEqual((set(written), set(result)), (self.FIELDS, self.FIELDS))

    def test_the_default_is_the_home_folder(self):
        self.save(planted_log("x"))
        _, result = self.run_main("write", self.source)
        self.assertEqual(Path(result["shared_log"]), self.root / "home" / "logs" / "run-1.jsonl")

    def test_nothing_found_is_not_a_problem(self):
        code, result = self.run_main("find", "run-1", "--in", self.root)
        self.assertEqual((code, result["result"]), (0, "not_found"))

    def test_what_cannot_be_done_gives_exit_code_2(self):
        for arguments in [("write", self.root / "none"), ("find", "run-1", "--in", self.root / "none")]:
            code, result = self.run_main(*arguments)
            self.assertEqual((code, result["result"], set(result)), (2, "problem", self.FIELDS))


if __name__ == "__main__":
    unittest.main()
