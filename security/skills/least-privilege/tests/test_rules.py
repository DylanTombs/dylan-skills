import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from rules import Call, broad_reason, is_read_only, matches, parse_rule, redact, split_command, suggest  # noqa: E402

PROJECT = Path("/work/app")
HOME = Path("/home/me")


def hit(rule, tool, arg=None, source_dir=PROJECT):
    return matches(parse_rule(rule), Call(tool, arg), PROJECT, HOME, source_dir)


class Parse(unittest.TestCase):
    def test_tool_and_spec(self):
        rule = parse_rule("Bash(git diff *)")
        self.assertEqual((rule.tool, rule.spec, rule.text), ("Bash", "git diff *", "Bash(git diff *)"))

    def test_bare(self):
        self.assertEqual(parse_rule("WebFetch").spec, None)


class Split(unittest.TestCase):
    def test_separators(self):
        self.assertEqual(split_command("a && b || c; d | e |& f & g\nh"), list("abcdefgh"))

    def test_quotes_and_redirects_are_not_separators(self):
        self.assertEqual(split_command("git commit -m 'a && b; c' 2>&1"), ["git commit -m 'a && b; c' 2>&1"])
        self.assertEqual(split_command('echo "x|y" &> log'), ['echo "x|y" &> log'])

    def test_heredoc_bodies_are_not_commands(self):
        command = "python3 - <<'EOF'\nimport json; print(1)\nEOF\necho done"
        self.assertEqual(split_command(command), ["python3 - <<'EOF'", "echo done"])
        self.assertEqual(split_command("cat <<-END > f\n\tx | y\n\tEND"), ["cat <<-END > f"])
        self.assertEqual(split_command("cat <<< 'a; b'"), ["cat <<< 'a; b'"])

    def test_control_flow_keywords_are_dropped(self):
        self.assertEqual(split_command("for f in a b; do\n  git add $f\ndone"), ["git add $f"])
        self.assertEqual(split_command("if test -f x; then echo y; else echo n; fi"), ["test -f x", "echo y", "echo n"])
        self.assertEqual(split_command("while read l; do { echo $l; }; done"), ["read l", "echo $l"])


class BashRules(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(hit("Bash(npm run build)", "Bash", "npm run build"))
        self.assertFalse(hit("Bash(npm run build)", "Bash", "npm run build --watch"))

    def test_trailing_wildcard_matches_bare_command_and_respects_word(self):
        self.assertTrue(hit("Bash(git diff *)", "Bash", "git diff"))
        self.assertTrue(hit("Bash(git diff *)", "Bash", "git diff --stat"))
        self.assertFalse(hit("Bash(ls *)", "Bash", "lsof"))
        self.assertTrue(hit("Bash(ls*)", "Bash", "lsof"))

    def test_legacy_colon_star(self):
        self.assertTrue(hit("Bash(npm run test:*)", "Bash", "npm run test --watch"))

    def test_middle_wildcard(self):
        self.assertTrue(hit("Bash(git * main)", "Bash", "git push origin main"))
        self.assertFalse(hit("Bash(git * main)", "Bash", "git log"))

    def test_bare_and_star_match_all(self):
        self.assertTrue(hit("Bash", "Bash", "rm -rf x"))
        self.assertTrue(hit("Bash(*)", "Bash", "rm -rf x"))

    def test_wrappers_are_stripped(self):
        self.assertTrue(hit("Bash(npm test *)", "Bash", "timeout 30 npm test"))
        self.assertTrue(hit("Bash(npm test *)", "Bash", "nohup npm test"))

    def test_other_tool_never_matches(self):
        self.assertFalse(hit("Bash(git *)", "Read", "/work/app/git"))


class PathRules(unittest.TestCase):
    def test_relative_to_project(self):
        self.assertTrue(hit("Read(./src/**)", "Read", "/work/app/src/a/b.py"))
        self.assertFalse(hit("Read(./src/**)", "Read", "/work/app/tests/b.py"))

    def test_bare_filename_matches_any_depth(self):
        self.assertTrue(hit("Read(.env)", "Read", "/work/app/api/.env"))
        self.assertTrue(hit("Read(./.env.*)", "Read", "/work/app/.env.local"))

    def test_single_star_stays_in_segment(self):
        self.assertTrue(hit("Read(./src/*.py)", "Read", "/work/app/src/a.py"))
        self.assertFalse(hit("Read(./src/*.py)", "Read", "/work/app/src/x/a.py"))

    def test_absolute_home_and_settings_anchor(self):
        self.assertTrue(hit("Read(//etc/hosts)", "Read", "/etc/hosts"))
        self.assertTrue(hit("Read(~/notes/**)", "Read", "/home/me/notes/a.md"))
        self.assertTrue(hit("Edit(/src/**)", "Edit", "/work/app/src/a.py"))
        self.assertTrue(hit("Read(/rules/**)", "Read", "/home/me/.claude/rules/a.md", source_dir=HOME / ".claude"))

    def test_edit_rule_covers_write(self):
        self.assertTrue(hit("Edit(./src/**)", "Write", "/work/app/src/new.py"))
        self.assertTrue(hit("Edit", "NotebookEdit", "/anywhere/n.ipynb"))

    def test_relative_call_path_resolves_against_project(self):
        self.assertTrue(hit("Read(./src/**)", "Read", "src/app.py"))


class OtherRules(unittest.TestCase):
    def test_webfetch_domains(self):
        self.assertTrue(hit("WebFetch(domain:docs.python.org)", "WebFetch", "https://docs.python.org/3/"))
        self.assertFalse(hit("WebFetch(domain:python.org)", "WebFetch", "https://docs.python.org/3/"))
        self.assertTrue(hit("WebFetch(domain:*.python.org)", "WebFetch", "https://a.docs.python.org/"))
        self.assertFalse(hit("WebFetch(domain:*.python.org)", "WebFetch", "https://python.org/"))
        self.assertTrue(hit("WebFetch(domain:example.*)", "WebFetch", "https://example.org/"))
        self.assertFalse(hit("WebFetch(domain:example.*)", "WebFetch", "https://example.evil.com/"))
        self.assertTrue(hit("WebFetch", "WebFetch", "https://anything.dev/"))

    def test_mcp(self):
        self.assertTrue(hit("mcp__github", "mcp__github__create_issue"))
        self.assertTrue(hit("mcp__github__*", "mcp__github__create_issue"))
        self.assertTrue(hit("mcp__github__create_issue", "mcp__github__create_issue"))
        self.assertFalse(hit("mcp__github__get_issue", "mcp__github__create_issue"))
        self.assertFalse(hit("mcp__git", "mcp__github__create_issue"))

    def test_agent_type(self):
        self.assertTrue(hit("Agent(Explore)", "Agent", "Explore"))
        self.assertFalse(hit("Agent(Explore)", "Agent", "Plan"))


class Broad(unittest.TestCase):
    def reason(self, text):
        return broad_reason(parse_rule(text), PROJECT, HOME, PROJECT)

    def test_broad(self):
        for text in ("Bash", "Bash(*)", "Bash(python3 *)", "Bash(npx *)", "Bash(curl *)", "Bash(git *)", "Bash(.venv/bin/python *)", "Bash(python3.13 *)",
                     "WebFetch", "WebFetch(domain:*)", "Edit", "Read(//**)"):
            self.assertTrue(self.reason(text), text)

    def test_narrow(self):
        for text in ("Bash(git status)", "Bash(git diff *)", "Bash(python3 -m pytest *)",
                     "WebFetch(domain:docs.python.org)", "Edit(./src/**)", "mcp__github__get_issue"):
            self.assertIsNone(self.reason(text), text)


class Suggest(unittest.TestCase):
    def test_bash(self):
        cases = {
            "git commit -m 'x'": "Bash(git commit *)",
            "python3 -m pytest -q": "Bash(python3 -m pytest *)",
            "python3 scripts/seed.py --rows 5": "Bash(python3 scripts/seed.py *)",
            "ruff check src": "Bash(ruff check *)",
            "ls -la": "Bash(ls *)",
            "timeout 30 npm test": "Bash(npm test *)",
            ".venv/bin/python -m pytest -q": "Bash(.venv/bin/python -m pytest *)",
        }
        for command, rule in cases.items():
            self.assertEqual(suggest(Call("Bash", command)), rule, command)

    def test_inline_code_gets_no_wildcard(self):
        self.assertEqual(suggest(Call("Bash", "python3 -c 'print(1)'")), "Bash(python3 -c 'print(1)')")

    def test_other_tools(self):
        self.assertEqual(suggest(Call("WebFetch", "https://Docs.Python.org/x")), "WebFetch(domain:docs.python.org)")
        self.assertEqual(suggest(Call("mcp__github__create_issue", None)), "mcp__github__create_issue")
        self.assertEqual(suggest(Call("Read", "/etc/app/x.conf")), "Read(//etc/app/**)")
        self.assertEqual(suggest(Call("Edit", "src/app.py")), "Edit(./src/**)")


class ReadOnly(unittest.TestCase):
    def test_read_only(self):
        for command in ("ls -la", "cat a.txt", "grep -n x src", "head -5 f 2>&1", "cd src", "git status",
                        "find . -name '*.py'", "sed -n 1,5p f", "wc -l f > /dev/null"):
            self.assertTrue(is_read_only(command), command)

    def test_not_read_only(self):
        for command in ("cat a > b", "echo x >> log", "find . -delete", "find . -exec rm {} +", "sed -i s/a/b/ f",
                        "rm -rf x", "git push", "python3 x.py"):
            self.assertFalse(is_read_only(command), command)


class Redact(unittest.TestCase):
    def test_masks_secret_assignments_and_flags(self):
        self.assertEqual(redact("API_KEY=abc123 npm test"), "API_KEY=*** npm test")
        self.assertEqual(redact("export GITHUB_TOKEN='x y'"), "export GITHUB_TOKEN=***")
        self.assertEqual(redact("curl -H 'Authorization: Bearer abc.def' x"), "curl -H 'Authorization: Bearer *** x")
        self.assertEqual(redact("mysql --password=hunter2 db"), "mysql --password=*** db")

    def test_masks_long_tokens(self):
        self.assertEqual(redact("gh auth login --with-token ghp_" + "a1" * 18), "gh auth login --with-token ***")

    def test_long_tool_names_are_not_tokens(self):
        self.assertEqual(redact("mcp__claude_ai_Notion__notion-search"), "mcp__claude_ai_Notion__notion-search")

    def test_leaves_ordinary_commands(self):
        for command in ("git commit -m 'fix: parse empty lines'", "python3 -m pytest tests/test_app.py -q",
                        "WebFetch(domain:docs.python.org)"):
            self.assertEqual(redact(command), command)


if __name__ == "__main__":
    unittest.main()
