import hashlib
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / "skills/caelora-sdd"
SOURCE = SKILL / "scripts/caelora_sdd.py"
EXAMPLE = REPO / "examples/minimal-shelf-app"
MODULE = importlib.util.spec_from_file_location("caelora_sdd", SOURCE)
CLI = importlib.util.module_from_spec(MODULE)
MODULE.loader.exec_module(CLI)


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.sandbox = Path(directory.name).resolve()
        self.env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(self.sandbox)}
        self.root = self.sandbox / "project"
        self.root.mkdir()

    def call(self, *args, expected=0, script=SOURCE):
        result = subprocess.run(
            [sys.executable, "-B", str(script), *args, "--root", str(self.root)],
            capture_output=True, encoding="utf-8", env=self.env,
        )
        self.assertEqual(result.returncode, expected, (result.stdout, result.stderr))
        return result.stdout + result.stderr

    def put(self, path, text):
        dest = self.root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("w", encoding="utf-8", newline="") as stream:
            stream.write(text)
        return dest

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, env=self.env, capture_output=True, check=True).stdout

    def symlink(self, name, target, *, directory=False):
        link = self.root / name
        try:
            link.symlink_to(target, target_is_directory=directory)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        return link

    def start_git(self):
        if not shutil.which("git"):
            self.skipTest("Git unavailable")
        self.git("-c", "init.templateDir=", "init")
        self.git("config", "user.name", "Test Author")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")

    def test_version_function(self):
        self.assertFalse(CLI.supported_version((3, 8, 12)))
        self.assertTrue(CLI.supported_version((3, 9, 0)))
        with patch.object(CLI.sys, "version_info", (3, 8, 12)):
            with patch("builtins.print") as output:
                self.assertEqual(CLI.main([]), 2)
                output.assert_called_once_with("CAELORA requires Python 3.9 or newer.")

    def test_template_payloads_match(self):
        pairs = {
            "snippet-en.md": CLI.SNIPPETS["en"], "snippet-zh.md": CLI.SNIPPETS["zh"],
            "spec-index.md": CLI.STARTERS["docs/spec/index.md"],
            "spec-decisions.md": CLI.STARTERS["docs/spec/decisions.md"],
            "tasks-ledger.md": CLI.STARTERS["tasks/todo.md"],
        }
        for name, payload in pairs.items():
            self.assertEqual((SKILL / "templates" / name).read_text(encoding="utf-8"), payload)

    def test_init_and_uninstall(self):
        self.call("init")
        script = self.root / CLI.SCRIPT
        header, payload = script.read_bytes().split(b"\n", 1)
        self.assertIn(hashlib.sha256(payload).hexdigest().encode("ascii"), header)
        self.assertEqual(payload, SOURCE.read_bytes())
        self.assertEqual((self.root / "AGENTS.md").read_text(encoding="utf-8"), CLI.SNIPPETS["en"])
        self.assertIn("@AGENTS.md", (self.root / "CLAUDE.md").read_text(encoding="utf-8"))
        for folder in CLI.FOLDERS:
            self.assertTrue((self.root / folder).is_dir())
        self.call("init", "--upgrade", script=script)
        self.assertEqual(script.read_bytes().split(b"\n", 1)[1], payload)
        doc = self.put("docs/spec/modules/store.md", "# Existing work\n")
        self.call("uninstall", script=script)
        self.call("uninstall")
        self.assertTrue(doc.exists())
        for name in (*CLI.HOSTS, CLI.SCRIPT, CLI.MANIFEST):
            self.assertFalse((self.root / name).exists(), name)

    def test_existing_docs_and_modified_script_survive(self):
        doc = self.put("tasks/todo.md", "My document")
        self.call("init", "--no-claude-bridge")
        script = self.put(CLI.SCRIPT, "# local edit\n")
        self.call("init")
        self.call("init", "--upgrade", expected=2)
        self.call("uninstall")
        self.assertEqual(doc.read_bytes(), b"My document")
        self.assertEqual(script.read_bytes(), b"# local edit\n")

    def test_claude_only_crlf_and_idempotence(self):
        original = "# 团队\r\n\r\nSome instructions"
        path = self.put("CLAUDE.md", original)
        self.call("init", "--lang", "zh", "--no-claude-bridge")
        first = path.read_bytes()
        self.assertNotIn(b"\n", first.replace(b"\r\n", b""))
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.call("init", "--lang", "zh")
        self.assertEqual(path.read_bytes(), first)
        self.call("uninstall")
        self.assertEqual(path.read_bytes(), original.encode("utf-8"))

    def test_disable_bridge(self):
        self.call("init", "--no-claude-bridge")
        self.assertFalse((self.root / "CLAUDE.md").exists())

    def test_shared_host_symlink_uses_one_managed_block(self):
        for host in CLI.HOSTS:
            with self.subTest(host=host):
                original = b"# My instructions\r\nKeep this"
                primary = self.put(host, original.decode("utf-8"))
                other = next(name for name in CLI.HOSTS if name != host)
                link = self.symlink(other, host)
                self.call("init")
                first = primary.read_bytes()
                self.assertIn(b"## Specs and tasks", first)
                self.assertNotIn(b"@AGENTS.md", first)
                self.assertEqual(first.count(CLI.START.encode()), 1)
                self.call("init")
                self.assertEqual(primary.read_bytes(), first)
                manifest = json.loads((self.root / CLI.MANIFEST).read_bytes())
                self.assertEqual(list(manifest["hosts"]), ["AGENTS.md"])
                self.call("uninstall")
                self.assertEqual(primary.read_bytes(), original)
                self.assertTrue(link.is_symlink())
                link.unlink()
                primary.unlink()

    def test_shared_host_hardlink_uses_one_managed_block(self):
        original = b"# Shared hardlink instructions\n"
        agents = self.put("AGENTS.md", original.decode("utf-8"))
        claude = self.root / "CLAUDE.md"
        os.link(agents, claude)
        self.call("init")
        first = agents.read_bytes()
        self.assertTrue(agents.samefile(claude))
        self.assertIn(b"## Specs and tasks", first)
        self.assertNotIn(b"@AGENTS.md", first)
        self.assertEqual(first.count(CLI.START.encode()), 1)
        self.call("uninstall")
        self.assertTrue(agents.samefile(claude))
        self.assertEqual(agents.read_bytes(), original)

    def test_uninstall_preserves_user_additions(self):
        self.call("init")
        agents = self.root / "AGENTS.md"
        self.put("AGENTS.md", agents.read_text(encoding="utf-8") + "Local note\n")
        self.call("uninstall")
        self.assertEqual(agents.read_bytes(), b"Local note\n")

    def test_invalid_markers_refuse_before_writes(self):
        for text in (CLI.START, CLI.SNIPPETS["en"] * 2, CLI.END + "\n" + CLI.START):
            with self.subTest(text=text):
                path = self.put("CLAUDE.md", text)
                self.call("init", expected=2)
                self.assertEqual(path.read_bytes(), text.encode("utf-8"))
                self.assertFalse((self.root / CLI.SCRIPT).exists())

    def test_fenced_example_markers_survive_init_and_uninstall_byte_for_byte(self):
        text = ("\ufeff```markdown\r\n" + CLI.START + "\r\n``` trailing text\r\n" + CLI.END +
                "\r\n```\n\n~~~~markdown\n~~~\n" + CLI.SNIPPETS["en"] + "~~~~")
        agents = self.put("AGENTS.md", text)
        original = agents.read_bytes()
        self.call("init")
        installed = agents.read_bytes()
        self.assertTrue(installed.startswith(original))
        self.assertEqual(installed.count(CLI.START.encode()), 3)
        self.call("init", "--lang", "zh")
        self.assertTrue(agents.read_bytes().startswith(original))
        self.call("uninstall")
        self.assertEqual(agents.read_bytes(), original)

    def test_unclosed_fence_refuses_append_before_writes(self):
        agents = self.put("AGENTS.md", "```md\n" + CLI.START + "\n")
        original = agents.read_bytes()
        self.assertIn(CLI.INVALID, self.call("init", expected=2))
        self.assertEqual(agents.read_bytes(), original)
        self.assertFalse((self.root / CLI.MANIFEST).exists())

    def test_install_rolls_back_failed_midway_and_manifest_writes(self):
        agents = self.put("AGENTS.md", "# Existing instructions\r\nKeep this")
        original = agents.read_bytes()
        args = SimpleNamespace(lang="en", no_claude_bridge=False, upgrade=False)
        write = CLI.write_text
        for failed_name in ("caelora_sdd.py", "manifest.json"):
            with self.subTest(failed_name=failed_name):
                def fail_after_partial_write(path, content):
                    if path.name == failed_name:
                        write(path, content[:10])
                        raise OSError("injected failure")
                    write(path, content)

                with patch.object(CLI, "write_text", side_effect=fail_after_partial_write):
                    with self.assertRaisesRegex(OSError, "injected failure"):
                        CLI.install(self.root.resolve(), args)
                self.assertEqual(agents.read_bytes(), original)
                self.assertEqual(list(self.root.iterdir()), [agents])

    def test_install_restores_existing_upgrade_files_if_manifest_write_fails(self):
        self.call("init")
        script = self.put(CLI.SCRIPT, "# Older installed script\n")
        manifest_path = self.root / CLI.MANIFEST
        manifest = json.loads(manifest_path.read_bytes())
        manifest["script"] = hashlib.sha256(script.read_bytes()).hexdigest()
        self.put(CLI.MANIFEST, json.dumps(manifest))
        originals = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}

        def fail_manifest(path, _manifest):
            path.write_bytes(b"{")
            raise OSError("injected failure")

        args = SimpleNamespace(lang="zh", no_claude_bridge=False, upgrade=True)
        with patch.object(CLI, "write_json", side_effect=fail_manifest):
            with self.assertRaisesRegex(OSError, "injected failure"):
                CLI.install(self.root.resolve(), args)
        self.assertEqual({path: path.read_bytes() for path in originals}, originals)

    def test_bad_ledger_and_finished_cards(self):
        self.put("docs/spec/decisions.md", "## DEC-001 First\n## DEC-001 Second\n")
        self.put("docs/spec/modules/tall.md", "line\n" * 81)
        for number in range(6):
            self.put(f"tasks/active/{number}.md", "**Status:** Done\n" if not number else "# Open\n")
        result = json.loads(self.call("audit", "--json", "--all", expected=1))
        codes = [finding["code"] for finding in result["findings"]]
        self.assertEqual(codes.count(CLI.DUPLICATE), 1)
        self.assertEqual(codes.count(CLI.LONG), 1)
        self.assertEqual(codes.count(CLI.ACTIVE), 2)

    def test_decisions_only_count_headings_and_first_table_column(self):
        self.put("docs/spec/decisions.md", "\ufeff## Choice DEC-001\r\n"
                 "- DEC-001 was replaced by DEC-002\r\n"
                 "| Notes | DEC-001 |\r\n| `DEC-002` | Another choice |\r\n"
                 "## DEC-0020 is a different decision\r\n"
                 "| DEC-001 | Duplicate |\r\n## Repeated DEC-002\r\n")
        result = json.loads(self.call("audit", "--json", expected=1))
        self.assertEqual([(item["code"], item["line"]) for item in result["findings"]],
                         [(CLI.DUPLICATE, 6), (CLI.DUPLICATE, 7)])

    def test_baseline_keeps_other_and_new_findings(self):
        path = self.put("README.md", "[old](absent?private=hide)\n")
        self.put("tasks/todo.md", "line\n" * 61)
        report = self.call("audit", "--strict", expected=1)
        self.assertIn("README.md:1 " + CLI.BROKEN, report)
        self.assertNotIn("private=hide", report)
        self.call("audit", "--save-baseline")
        self.assertTrue((self.root / CLI.BASELINE).exists())
        self.call("audit", "--strict")
        self.put("README.md", "\n" + path.read_text(encoding="utf-8") + "[new](other)\n")
        result = json.loads(self.call("audit", "--json", expected=1))
        self.assertEqual([item["line"] for item in result["findings"]], [3])

    def test_links_with_titles_references_and_ignored_targets(self):
        self.put("files/a (b).md", "# File\n")
        self.put("README.md", """[file](<files/a (b).md> "Title")
[encoded](files/a%20(b).md)
[ref]: <files/a (b).md>
[web](https://example.invalid)
[email](mailto:no@example.invalid)
[anchor](#title)
`[code](missing)`
```md
[example](missing)
```
""")
        self.call("audit", "--strict")

    def test_caps_and_strict_warnings(self):
        for number in range(17):
            self.put(f"docs/spec/modules/{number}.md", "line\n" * 81)
        result = json.loads(self.call("audit", "--json"))
        self.assertEqual(len(result["findings"]), 15)
        self.assertEqual(result["omitted"], 2)
        result = json.loads(self.call("audit", "--strict", "--json", "--all", expected=1))
        self.assertEqual(len(result["findings"]), 17)

    def test_outside_symlink_is_refused(self):
        outside = self.sandbox / "outside"
        outside.mkdir()
        self.symlink("docs", outside, directory=True)
        for command in ("init", "audit", "gate"):
            output = self.call(command, expected=2)
            self.assertIn(CLI.OUTSIDE, output)
            self.assertNotIn(str(outside), output)
        self.assertEqual(list(outside.iterdir()), [])

    def test_dependency_directories_are_pruned_before_symlink_checks(self):
        outside = self.sandbox / "outside"
        outside.mkdir()
        (outside / "interpreter").touch()
        self.put(".venv/bin/stub", "stub\n")
        self.symlink(".venv/bin/python", outside / "interpreter")
        self.symlink("vendor", outside, directory=True)
        self.put("node_modules/package/README.md", "[Missing third-party file](missing-third-party.md)\n")
        self.put("README.md", "# Project\n")
        self.call("audit", "--strict")
        self.start_git()
        self.git("add", "README.md")
        self.call("gate", "--strict")
        self.call("gate", "--strict", "--worktree")
        self.symlink("project-source", outside, directory=True)
        self.assertIn(CLI.OUTSIDE, self.call("audit", expected=2))

    def test_outside_markdown_path_is_refused_without_echo(self):
        self.put("README.md", "[file](../sensitive.md)\n")
        output = self.call("audit", expected=2)
        self.assertIn("README.md:1 " + CLI.OUTSIDE, output)
        self.assertNotIn("sensitive", output)

    def test_outside_links_report_editor_line_and_hide_windows_or_relative_target(self):
        for target in ("../../hidden-name.md", r"C:\hidden-name.md"):
            with self.subTest(target=target):
                self.put("docs/notes.md", "\ufeff# Before\x0c\u2028still line one\r\n[ref]: " + target + "\r\n")
                output = self.call("gate", "--json", expected=2)
                self.assertNotIn("hidden-name", output)
                self.assertEqual(json.loads(output)["findings"], [
                    {"path": "docs/notes.md", "line": 2, "code": CLI.OUTSIDE, "severity": "error"},
                ])

    def test_non_utf8_markdown_is_one_file_error_and_audit_continues(self):
        self.put("bad.md", "").write_bytes(b"bad\xff\x80\n")
        self.put("notes.md", "\ufeff[ref]: missing.md\n")
        output = json.loads(self.call("audit", "--json", expected=1))
        self.assertEqual(output["findings"], [
            {"path": "bad.md", "line": None, "code": CLI.INVALID, "severity": "error"},
            {"path": "notes.md", "line": 1, "code": CLI.BROKEN, "severity": "error"},
        ])

    def test_non_git_fallback_and_quiet(self):
        other = self.sandbox / "isolated"
        other.mkdir()
        if shutil.which("git"):
            self.git("init", "--bare", str(other))
            self.root = other
        output = self.call("gate")
        self.assertEqual(sum(line.startswith("INFO") for line in output.splitlines()), 1)
        self.assertEqual(self.call("gate", "--quiet"), "")

    def test_git_ceiling_excludes_parent_repository(self):
        if not shutil.which("git"):
            self.skipTest("Git unavailable")
        self.git("-c", "init.templateDir=", "init", str(self.sandbox))
        self.assertIn("INFO Git work tree unavailable", self.call("gate"))

    def test_internal_git_failure_has_distinct_code(self):
        self.start_git()
        self.put(".git/index", "invalid index")
        output = self.call("gate", expected=3)
        self.assertIn("CAELORA_E010_CHECK_FAILED", output)
        self.assertNotIn(CLI.INVALID, output)

    def test_staged_mismatch_and_worktree_override(self):
        self.start_git()
        self.put("文档.md", "# Staged\n")
        self.git("add", ".")
        self.put("文档.md", "# Working\n")
        output = self.call("gate", expected=1)
        self.assertIn("文档.md " + CLI.MISMATCH, output)
        self.call("gate", "--worktree")

    def test_staged_deletion_recreated_in_worktree(self):
        self.start_git()
        self.put("note.md", "# Original\n")
        self.git("add", ".")
        self.git("-c", "core.hooksPath=/dev/null", "commit", "-m", "Add note")
        self.git("rm", "note.md")
        self.put("note.md", "# Recreated\n")
        self.assertIn("note.md " + CLI.MISMATCH, self.call("gate", expected=1))

    def test_staged_secret_is_detected_without_echo(self):
        self.start_git()
        private = "-----BEGIN " + "PRIVATE KEY-----"
        self.put("fixture.pem", "one\n" + private + "\n")
        self.git("add", ".")
        self.put("fixture.pem", "harmless\n")
        output = self.call("gate", expected=1)
        self.assertIn("fixture.pem:2 " + CLI.SECRET, output)
        self.assertNotIn(private, output)
        self.call("gate", "--worktree")

    def test_staged_batch_drains_oversized_blob_and_reads_the_next_object(self):
        self.start_git()
        first = self.put("a.bin", "large\x00\n" * 1000)
        private = "-----BEGIN " + "PRIVATE KEY-----"
        last = self.put("z.pem", "one\n" + private + "\n")
        self.git("add", ".")
        findings = []
        with patch.dict(os.environ, self.env), patch.object(CLI, "LARGE", 256):
            entries = CLI.project_index(self.root)
            with patch.object(CLI.subprocess, "Popen", wraps=subprocess.Popen) as popen:
                CLI.scan_index(findings, self.root, entries)
            popen.assert_called_once()
            self.assertEqual(popen.call_args.args[0][-2:], ["cat-file", "--batch"])
        self.assertEqual([(item["path"], item["code"], item["line"]) for item in findings],
                         [(first.name, CLI.BIG, None), (last.name, CLI.SECRET, 2)])

    def test_large_worktree_file(self):
        with (self.root / "large.bin").open("wb") as stream:
            stream.truncate(CLI.LARGE + 1)
        self.assertIn(CLI.BIG, self.call("gate", "--worktree", expected=1))

    def test_fresh_init_git_clone_passes_gate(self):
        self.start_git()
        self.call("init")
        self.git("add", ".")
        self.git("-c", "core.hooksPath=/dev/null", "commit", "-m", "Initialize SDD")
        cloned = self.sandbox / "cloned-adopter"
        self.git("clone", "--no-local", str(self.root), str(cloned))
        self.root = cloned
        self.call("gate", "--strict", script=cloned / CLI.SCRIPT)

    def test_example_runs_with_installed_copy(self):
        self.root = EXAMPLE
        script = EXAMPLE / CLI.SCRIPT
        header, payload = script.read_bytes().split(b"\n", 1)
        self.assertEqual(payload, SOURCE.read_bytes())
        self.assertIn(hashlib.sha256(payload).hexdigest().encode("ascii"), header)
        self.assertEqual(json.loads((EXAMPLE / CLI.MANIFEST).read_bytes())["script"],
                         hashlib.sha256(script.read_bytes()).hexdigest())
        self.call("audit", "--strict", script=script)
        self.call("gate", "--strict", script=script)


if __name__ == "__main__":
    unittest.main()
