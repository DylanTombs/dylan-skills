import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_evals as ce  # noqa: E402

CASE = "schema_version: \"1.1\"\nname: demo\ncontext:\n  scaffold_script: scaffold.sh\nexecution:\n  prompt: hi\n"


def make_case(root: Path, files: dict) -> Path:
    case = root / "demo"
    for rel, text in files.items():
        path = case / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return case


class CheckCase(unittest.TestCase):
    def check(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            return ce.check_case(make_case(Path(tmp), files))

    def test_good_case(self):
        self.assertEqual(self.check({"case.yaml": CASE, "scaffold.sh": "", "graders/a.md": "---\ntype: llm\n---\n"}), [])

    def test_prompt_md_is_enough(self):
        self.assertEqual(self.check({"prompt.md": "hi", "graders/a.md": "x"}), [])

    def test_needs_prompt(self):
        self.assertTrue(any("prompt" in e for e in self.check({"graders/a.md": "x"})))

    def test_needs_grader(self):
        self.assertTrue(any("grader" in e for e in self.check({"prompt.md": "hi"})))

    def test_missing_scaffold(self):
        self.assertTrue(any("scaffold" in e for e in self.check({"case.yaml": CASE, "graders/a.md": "x"})))


class Discovery(unittest.TestCase):
    def test_finds_cases_and_skips_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_case(root / "evals", {"prompt.md": "hi", "graders/a.md": "x"})
            (root / "evals/results/run").mkdir(parents=True)
            self.assertEqual([p.name for p in ce.find_cases(root / "evals")], ["demo"])

    def test_real_repo_is_valid(self):
        root = Path(__file__).resolve().parents[1]
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(ce.main([str(root / d) for d in ce.DEFAULT_DIRS]), 0)


if __name__ == "__main__":
    unittest.main()
