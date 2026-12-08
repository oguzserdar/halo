"""Frozen eval settings: an official run (task set role eval, or --used-for official) needs a committed, unchanged
FROZEN_SETTINGS.json marked frozen that its settings match; dev, val, eval-params and hand-heldout runs do not. The roles
are passed as strings, so the rule does not depend on which folders or roles tasksets.py knows."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eval import frozen  # noqa: E402
from eval.answers import request_seed  # noqa: E402
from tasksets import load_taskset  # noqa: E402
from test_tasksets import generated_set  # noqa: E402

SETTINGS = {"role": "dev", "prompt_version": "v2", "n": 16, "max_tokens": 16384, "thinking": "off",
            "chat_template_kwargs": {"enable_thinking": False}, "temperature": 0.8, "top_p": 0.95, "top_k": -1,
            "min_p": 0.0, "repetition_penalty": 1.0, "seed": 1234, "model_revision": "base@abc", "model": "m"}


def dev_run(folder: Path, taskset, settings: dict, slots=None) -> Path:
    """A dev run's answers file and settings beside it; returns the settings path. ``slots`` defaults to all."""
    answers = folder / "dev.jsonl"
    slots = slots if slots is not None else [(t, i) for t in taskset.tasks for i in range(settings["n"])]
    answers.write_text("".join(json.dumps({
        "task": t.id, "spec_sha256": t.spec_sha256, "sample_index": i, "request_seed": request_seed(settings["seed"],
                                                                                                    t.id, i),
        "source": f"model:{settings['model']}", "message": {"role": "assistant", "content": "x"},
        "finish_reason": "stop"}) + "\n" for t, i in slots))
    source = folder / "dev.jsonl.settings.json"
    source.write_text(json.dumps(settings))
    return source


class Frozen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.dev_folder = generated_set(Path(tmp.name) / "dev", "dev", [("gray", {"dir": "b2g", "n": 4})])
        cls.dev = load_taskset(str(cls.dev_folder))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.path = self.repo / "FROZEN_SETTINGS.json"
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.registry = self.repo / "sets.json"
        self.registry.write_text(json.dumps({"active": {"dev": [{"set": str(self.dev_folder)}]}}))
        self.dev_settings = {**SETTINGS, "taskset": self.dev.name, "taskset_digest": self.dev.digest,
                             "tasks": self.dev.ids}
        self.freeze(dev_run(self.repo, self.dev, self.dev_settings))

    def freeze(self, source: Path, out: Path | None = None):
        return frozen.freeze(source, out or self.path, self.registry)

    def commit(self):
        git = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*git, "add", self.path.name], check=True)
        subprocess.run([*git, "commit", "-qm", "freeze"], check=True)

    def check(self, settings=SETTINGS, role="eval", used_for="debug"):
        return frozen.check(settings, role, used_for, self.path, self.registry)

    def test_other_roles_need_no_frozen_file(self):
        self.path.unlink()
        for role in ("dev", "val", "eval-params", "hand-heldout"):
            for used_for in ("debug", "val"):
                self.assertIsNone(self.check(role=role, used_for=used_for))
        self.assertRaisesRegex(SystemExit, "does not exist", self.check, role="dev", used_for="official")

    def test_committed_file_is_a_template_or_complete(self):
        committed = json.loads(frozen.FROZEN.read_text())
        self.assertFalse({"seeds", "model_revisions"} & set(committed))  # never restricted
        if committed.get("frozen") is True:  # frozen by the lead: every chosen setting is stated
            self.assertTrue(all(committed.get(k) is not None for k in frozen.EXACT))
            return
        self.assertIn("NOT FROZEN YET", committed["status"])
        self.path.write_text(frozen.FROZEN.read_text())  # the template, committed, as a clean checkout holds it
        self.commit()
        for role, used_for in (("eval", "debug"), ("dev", "official")):
            with self.subTest(role=role, used_for=used_for):
                self.assertRaisesRegex(SystemExit, "not frozen yet", self.check, role=role, used_for=used_for)

    def test_frozen_marker_required(self):
        data = json.loads(self.path.read_text())
        self.assertIs(data["frozen"], True)
        for marker in (False, "true", None):
            with self.subTest(marker=marker):
                self.path.write_text(json.dumps({**data, "frozen": marker}))
                self.commit()
                self.assertRaisesRegex(SystemExit, "not frozen yet", self.check)

    def test_settings_chosen_on_dev_only(self):
        for role in ("eval", "val", "hand-heldout", None):
            with self.subTest(role=role):
                source = dev_run(self.repo, self.dev, {**self.dev_settings, "role": role})
                with self.assertRaisesRegex(SystemExit, "chosen on dev only"):
                    self.freeze(source, self.repo / "other.json")

    def test_freezing_needs_the_registered_dev_run_to_have_returned_every_answer(self):
        out = self.repo / "other.json"
        all_slots = [(t, i) for t in self.dev.tasks for i in range(SETTINGS["n"])]
        def no_answers():
            source = dev_run(self.repo, self.dev, self.dev_settings)
            (self.repo / "dev.jsonl").unlink()
            return source

        def answers_of_another_seed():
            source = dev_run(self.repo, self.dev, {**self.dev_settings, "seed": 1})
            source.write_text(json.dumps(self.dev_settings))
            return source

        def answers_of_another_model():
            source = dev_run(self.repo, self.dev, {**self.dev_settings, "model": "other"})
            source.write_text(json.dumps(self.dev_settings))
            return source

        cases = {
            "no answers file": no_answers,
            "slots answered": lambda: dev_run(self.repo, self.dev, self.dev_settings, all_slots[:-1]),
            "does not belong": answers_of_another_seed,
            "not the dev set registered": lambda: dev_run(self.repo, self.dev,
                                                          {**self.dev_settings, "taskset": "items/other"}),
            "another version or part": lambda: dev_run(self.repo, self.dev,
                                                       {**self.dev_settings, "taskset_digest": "0" * 64}),
            "n must be a positive": lambda: dev_run(self.repo, self.dev, {**self.dev_settings, "n": 0}),
            "string content": answers_of_another_model,
        }
        for pattern, make in cases.items():
            with self.subTest(pattern=pattern), self.assertRaisesRegex(SystemExit, pattern):
                self.freeze(make(), out)
            self.assertFalse(out.exists())
        self.freeze(dev_run(self.repo, self.dev, self.dev_settings), out)
        self.assertEqual(json.loads(out.read_text())["dev_taskset_digest"], self.dev.digest)

    def test_official_needs_the_file_committed_and_clean(self):
        self.assertRaisesRegex(SystemExit, "not committed", self.check)
        self.commit()
        self.assertEqual(len(self.check()), 64)
        self.assertEqual(len(self.check(role="hand-heldout", used_for="official")), 64)
        self.path.write_text(self.path.read_text().replace("16384", "4096"))
        self.assertRaisesRegex(SystemExit, "uncommitted", self.check)
        self.path.unlink()
        self.assertRaisesRegex(SystemExit, "does not exist", self.check)

    def test_official_runs_need_the_frozen_file_to_name_the_current_dev_set(self):
        data = json.loads(self.path.read_text())
        self.path.write_text(json.dumps({**data, "dev_taskset_digest": "0" * 64}))
        self.commit()
        self.assertRaisesRegex(SystemExit, "another version of the dev set", self.check)

    def test_settings_must_match(self):
        self.commit()
        for change in ({"max_tokens": 4096}, {"thinking": "on"}, {"top_k": 20}, {"n": 4}, {"temperature": 0.7},
                       {"prompt_version": "v3"}):
            with self.subTest(change=change):
                self.assertRaisesRegex(SystemExit, "differ from the frozen", self.check, {**SETTINGS, **change})
        # seeds and the model revision are the judge's choice: any value passes
        self.assertEqual(len(self.check({**SETTINGS, "seed": 987654, "model_revision": "judge-fresh@1"})), 64)
        self.assertEqual(len(self.check({k: v for k, v in SETTINGS.items() if k not in ("seed", "model_revision")})),
                         64)


class CommittedOutsideGit(unittest.TestCase):
    """An export mounted in a rented container has no git: committed_clean reads the launcher's attestation."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "eval" / "FROZEN_SETTINGS.json"
        self.file.parent.mkdir()
        self.file.write_text('{"frozen": true}')
        for mock in (patch.object(frozen, "ROOT", self.root),
                     patch.object(frozen, "ATTESTATION", self.root / ".committed.json")):
            mock.start()
            self.addCleanup(mock.stop)

    def attest(self, sha: str):
        (self.root / ".committed.json").write_text(json.dumps({"files": {"eval/FROZEN_SETTINGS.json": sha}}))

    def test_an_export_is_clean_only_as_attested(self):
        self.assertFalse(frozen.committed_clean(self.file), "no attestation, no git: not clean")
        self.attest(hashlib.sha256(self.file.read_bytes()).hexdigest())
        self.assertTrue(frozen.committed_clean(self.file))
        self.file.write_text('{"frozen": false}')
        self.assertFalse(frozen.committed_clean(self.file), "changed after the attestation")

    def test_inside_git_the_attestation_is_ignored(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.attest(hashlib.sha256(self.file.read_bytes()).hexdigest())
        self.assertFalse(frozen.committed_clean(self.file), "untracked in git, whatever the attestation says")


if __name__ == "__main__":
    unittest.main()
