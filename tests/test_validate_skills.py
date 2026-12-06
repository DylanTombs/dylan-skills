import io
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_skills as vs  # noqa: E402


def make_skill(root: Path, folder: str, text: str) -> Path:
    path = root / folder / "SKILL.md"
    path.parent.mkdir(parents=True)
    path.write_text(text)
    return path


GOOD = "---\nname: demo\ndescription: Does a thing. Use when asked.\n---\n\n# Demo\n"


class Frontmatter(unittest.TestCase):
    def test_parses_keys(self):
        self.assertEqual(vs.frontmatter(GOOD), {"name": "demo", "description": "Does a thing. Use when asked."})

    def test_missing_block(self):
        self.assertIsNone(vs.frontmatter("# no frontmatter"))


class Check(unittest.TestCase):
    def check(self, folder, text):
        with tempfile.TemporaryDirectory() as tmp:
            return vs.check_skill(make_skill(Path(tmp), folder, text))

    def test_good_skill(self):
        self.assertEqual(self.check("demo", GOOD), [])

    def test_name_must_match_folder(self):
        self.assertTrue(any("folder" in e for e in self.check("other", GOOD)))

    def test_bad_name_chars(self):
        text = GOOD.replace("name: demo", "name: Demo_Skill")
        self.assertTrue(any("name" in e for e in self.check("Demo_Skill", text)))

    def test_description_required(self):
        self.assertTrue(any("description" in e for e in self.check("demo", "---\nname: demo\n---\n")))

    def test_description_too_long(self):
        text = GOOD.replace("Does a thing. Use when asked.", "x" * (vs.MAX_DESCRIPTION + 1))
        self.assertTrue(any("long" in e for e in self.check("demo", text)))

    def test_no_xml_tags(self):
        text = GOOD.replace("Does a thing.", "Does <b>a</b> thing.")
        self.assertTrue(any("tags" in e for e in self.check("demo", text)))

    def test_colon_space_breaks_strict_yaml(self):
        text = GOOD.replace("Does a thing.", "Does a thing: well.")
        self.assertTrue(any("YAML" in e for e in self.check("demo", text)))

    def test_hash_comment_breaks_strict_yaml(self):
        text = GOOD.replace("Does a thing.", "Does a thing #1.")
        self.assertTrue(any("YAML" in e for e in self.check("demo", text)))

    def test_quoted_value_is_fine(self):
        text = GOOD.replace("Does a thing. Use when asked.", '"Does a thing: well. Use when asked."')
        self.assertEqual(self.check("demo", text), [])

    def test_no_frontmatter(self):
        self.assertTrue(self.check("demo", "# Demo\n"))


class Repo(unittest.TestCase):
    def test_real_repo_is_valid(self):
        root = Path(__file__).resolve().parents[1]
        for skills_dir in vs.DEFAULT_DIRS:
            self.assertEqual(vs.check_all(root / skills_dir), {}, skills_dir)


class Main(unittest.TestCase):
    def test_checks_every_dir_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            good, bad = Path(tmp, "a"), Path(tmp, "b")
            make_skill(good, "demo", GOOD)
            make_skill(bad, "other", GOOD)
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(vs.main([str(good)]), 0)
                self.assertEqual(vs.main([str(good), str(bad)]), 1)

    def test_missing_dir(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(vs.main(["/nonexistent/skills"]), 2)


if __name__ == "__main__":
    unittest.main()
