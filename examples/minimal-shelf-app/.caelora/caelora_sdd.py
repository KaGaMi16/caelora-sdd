# caelora-sdd 1.0.0 sha256=7581cbde14469fd202d2ebbe5f8aa5f046569b025ea5652ab7c072e03122628b
"""Local project setup and checks for lightweight spec-driven development."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import unquote, urlsplit

VERSION = "1.0.0"
HEADER = "# caelora-sdd "
START = "<!-- caelora-sdd:start -->"
END = "<!-- caelora-sdd:end -->"
SCRIPT = ".caelora/caelora_sdd.py"
MANIFEST = ".caelora/manifest.json"
BASELINE = ".caelora/baseline.json"
HOSTS = ("AGENTS.md", "CLAUDE.md")
FOLDERS = ("docs/spec/modules", "docs/spec/history", "docs/plans", "tasks/active", "tasks/history")
LIMITS = {"docs/spec/index.md": 60, "docs/spec/decisions.md": 120, "tasks/todo.md": 60}
LARGE = 50_000_000
MISMATCH = "CAELORA_E001_INDEX_MISMATCH"
OUTSIDE = "CAELORA_E002_OUTSIDE_ROOT"
BROKEN = "CAELORA_E003_BROKEN_LINK"
DUPLICATE = "CAELORA_E004_DUPLICATE_DECISION"
BIG = "CAELORA_E005_LARGE_FILE"
SECRET = "CAELORA_E006_SECRET_PATTERN"
LONG = "CAELORA_E007_LONG_CARD"
ACTIVE = "CAELORA_E008_ARCHIVE_ACTIVE"
INVALID = "CAELORA_E009_INVALID_PROJECT_DATA"
INTERNAL = "CAELORA_E010_CHECK_FAILED"
SECRETS = re.compile(
    rb"-----BEGIN (?:[A-Z0-9]+ )*" + rb"PRIVATE " + rb"KEY-----"
    + rb"|\b(?:" + rb"AK" + rb"IA|AS" + rb"IA)[A-Z0-9]{16}\b"
    + rb"|\bgh" + rb"[pousr]_[A-Za-z0-9]{30,}\b"
    + rb"|\bgithub" + rb"_pat_[A-Za-z0-9_]{40,}\b"
    + rb"|\bxox" + rb"[baprs]-[A-Za-z0-9-]{10,}\b"
    + rb"|\bsk" + rb"-(?:proj-)?[A-Za-z0-9_-]{24,}\b"
)
LINK = re.compile(
    r'(?<!\\)\]\(\s*(?:<([^>]+)>|((?:[^\s()\\]|\\.|\([^()]*\))+))'
    r'''(?:\s+(?:"[^"]*"|'[^']*'|\([^()]*\)))?\s*\)'''
)
REFERENCE = re.compile(r'^ {0,3}\[[^\]]+\]:\s*(?:<([^>]+)>|(\S+))')
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
DONE = re.compile(
    r"(?im)^\s*(?:[-*]\s+)?\*{0,2}(?:status|状态)\*{0,2}\s*[:：]\*{0,2}\s*"
    r"\*{0,2}(?:done|closed|complete[d]?|finished|已完成|已完结|已归档)\*{0,2}\s*$"
)
DECISION = re.compile(r"^(?:#{1,6}\s+.*?\b|\|\s*`?)(DEC-\d{3,})\b")
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "venv", "env", "node_modules",
             ".tox", ".nox", ".mypy_cache", ".ruff_cache", "dist", "build", "target", "vendor"}


class Refused(Exception):
    """A request or project input that cannot be used safely."""

    def __init__(self, code, path=".", line=None):
        super().__init__(code)
        self.path = path
        self.line = line


def supported_version(version):
    return tuple(version[:2]) >= (3, 9)


def checked(root, path):
    try:
        inside = path.resolve().is_relative_to(root)
    except (RuntimeError, ValueError):
        raise Refused(OUTSIDE) from None
    if not inside:
        raise Refused(OUTSIDE)
    return path


def read_text(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return stream.read()


def write_text(path, content):
    with path.open("w", encoding="utf-8", newline="") as stream:
        stream.write(content)


def write_json(path, value):
    write_text(path, json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def load_object(path):
    try:
        value = json.loads(read_text(path))
    except (ValueError, UnicodeError):
        raise Refused(INVALID) from None
    if not isinstance(value, dict):
        raise Refused(INVALID)
    return value


def digest(data):
    return sha256(data).hexdigest()


def script_copy():
    source = read_text(Path(__file__))
    if source.startswith(HEADER):
        source = source.partition("\n")[2]
    return "{}{} sha256={}\n{}".format(HEADER, VERSION, digest(source.encode("utf-8")), source)


def managed_block(content):
    has_bom = content.startswith("\ufeff")
    lines = content.removeprefix("\ufeff").split("\n")
    markers = []
    for number, line in document_lines(line.removesuffix("\r") for line in lines):
        if START in line or END in line:
            if line not in (START, END):
                raise Refused(INVALID)
            markers.append((number, line))
    if not markers:
        return None
    if [marker for _, marker in markers] != [START, END]:
        raise Refused(INVALID)
    first, last = markers[0][0], markers[1][0]
    start = has_bom + sum(len(line) + 1 for line in lines[:first - 1])
    end = min(len(content), start + sum(len(line) + 1 for line in lines[first - 1:last]))
    if any(START in line or END in line for line in lines[first:last - 1]):
        raise Refused(INVALID)
    return start, end


def separator(content, newline):
    if not content:
        return ""
    return newline if content.endswith(("\n", "\r")) else newline * 2


def splice(content, block):
    old = managed_block(content)
    newline = "\r\n" if "\r\n" in content else "\n"
    block = block.replace("\n", newline)
    if old:
        start, end = old
        return content[:start] + block + content[end:], ""
    gap = separator(content, newline)
    updated = content + gap + block
    if managed_block(updated) is None:
        raise Refused(INVALID)
    return updated, gap


def manifest_data(path):
    if not path.exists():
        return {"hosts": {}, "script": None, "created": []}
    value = load_object(path)
    hosts = value.get("hosts")
    script = value.get("script")
    created = value.get("created")
    if (not isinstance(hosts, dict) or not isinstance(created, list)
            or not all(isinstance(name, str) and name in STARTERS for name in created)
            or script is not None and (not isinstance(script, str) or not re.fullmatch("[0-9a-f]{64}", script))):
        raise Refused(INVALID)
    for name, record in hosts.items():
        if (name not in HOSTS or not isinstance(record, dict)
                or type(record.get("created")) is not bool
                or record.get("separator") not in ("", "\n", "\n\n", "\r\n", "\r\n\r\n")):
            raise Refused(INVALID)
    return value


def install(root, args):
    paths = {name: checked(root, root / name) for name in
             (*HOSTS, *FOLDERS, *STARTERS, SCRIPT, MANIFEST)}
    for directory in (*FOLDERS, ".caelora"):
        path = root / directory
        if path.exists() and not path.is_dir():
            raise Refused(INVALID)
    for name in (*HOSTS, *STARTERS, SCRIPT, MANIFEST):
        if paths[name].exists() and not paths[name].is_file():
            raise Refused(INVALID)
    manifest = manifest_data(paths[MANIFEST])
    existing = {name: read_text(paths[name]) if paths[name].exists() else "" for name in HOSTS}
    for content in existing.values():
        managed_block(content)

    primary = "AGENTS.md"
    if paths["CLAUDE.md"].exists() and not paths["AGENTS.md"].exists():
        primary = "CLAUDE.md"
    shared_host = (paths["AGENTS.md"].exists() and paths["CLAUDE.md"].exists()
                   and paths["AGENTS.md"].samefile(paths["CLAUDE.md"]))
    blocks = {primary: SNIPPETS[args.lang]}
    if shared_host:
        other = "CLAUDE.md" if primary == "AGENTS.md" else "AGENTS.md"
        record = manifest["hosts"].pop(other, None)
        if record:
            manifest["hosts"].setdefault(primary, {"created": False, "separator": record["separator"]})
    elif primary == "AGENTS.md" and not args.no_claude_bridge:
        blocks["CLAUDE.md"] = START + "\n@AGENTS.md\n" + END + "\n"
    changes = {}
    for name, block in blocks.items():
        content, gap = splice(existing[name], block)
        manifest["hosts"].setdefault(name, {"created": not (paths[name].exists() or paths[name].is_symlink()),
                                            "separator": gap})
        if content != existing[name]:
            changes[name] = content

    script = paths[SCRIPT]
    if not script.exists() or args.upgrade:
        if script.exists() and digest(script.read_bytes()) != manifest["script"]:
            raise Refused(INVALID)
        changes[SCRIPT] = script_copy()
        manifest["script"] = digest(changes[SCRIPT].encode("utf-8"))
    for name, content in STARTERS.items():
        if not paths[name].exists():
            changes[name] = content
            if name not in manifest["created"]:
                manifest["created"].append(name)

    write_installation(root, paths, changes, manifest)
    print("CAELORA OK init")


def write_installation(root, paths, changes, manifest):
    missing = set()
    for directory in (*FOLDERS, ".caelora"):
        path = checked(root, root / directory).resolve()
        while not path.exists():
            missing.add(path)
            path = path.parent
    directories = []
    originals = []
    try:
        for path in sorted(missing, key=lambda path: (len(path.parts), path)):
            path.mkdir()
            directories.append(path)
        for name in (*changes, MANIFEST):
            path = checked(root, paths[name].resolve())
            originals.append((path, path.read_bytes() if path.exists() else None))
            if name == MANIFEST:
                write_json(path, manifest)
            else:
                write_text(path, changes[name])
    except Exception:
        rollback_error = None
        for path, original in reversed(originals):
            try:
                if original is None:
                    path.unlink(missing_ok=True)
                elif not path.exists() or path.read_bytes() != original:
                    path.write_bytes(original)
            except OSError as error:
                rollback_error = error
        for path in reversed(directories):
            try:
                path.rmdir()
            except OSError as error:
                rollback_error = error
        if rollback_error:
            raise rollback_error
        raise


def uninstall(root):
    manifest_path = checked(root, root / MANIFEST)
    if not manifest_path.exists():
        print("CAELORA OK uninstall")
        return
    manifest = manifest_data(manifest_path)
    script = checked(root, root / SCRIPT)
    changes = []
    for name, record in manifest["hosts"].items():
        path = checked(root, root / name)
        if not path.exists():
            continue
        content = read_text(path)
        block = managed_block(content)
        if block:
            start, end = block
            prefix = content[:start]
            gap = record["separator"]
            if gap and prefix.endswith(gap):
                prefix = prefix[:-len(gap)]
            changes.append((path, prefix + content[end:], record["created"]))

    remove_script = script.is_file() and digest(script.read_bytes()) == manifest["script"]
    for path, content, created in changes:
        if created and not content.strip():
            path.unlink()
        else:
            write_text(path, content)
    if remove_script:
        script.unlink()
    manifest_path.unlink()
    if not any(manifest_path.parent.iterdir()) and not manifest_path.parent.is_symlink():
        manifest_path.parent.rmdir()
    print("CAELORA OK uninstall")


def walk_files(root):
    files = []

    def fail(error):
        raise error

    for directory, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        base = Path(directory)
        dirs[:] = sorted(set(dirs) - SKIP_DIRS)
        for name in (*dirs, *names):
            checked(root, base / name)
        for name in sorted(names):
            path = base / name
            if name != ".git" and path.is_file():
                files.append(path)
    return files


def add(findings, root, path, code, line=None, warning=False, identity=""):
    findings.append({"path": path.relative_to(root).as_posix(), "line": line, "code": code,
                     "severity": "warning" if warning else "error", "_identity": identity})


def document_lines(lines):
    fence = None
    for number, line in enumerate(lines, 1):
        marker = FENCE.match(line)
        if marker:
            token, rest = marker.groups()
            if fence is None:
                if token[0] == "`" and "`" in rest:
                    yield number, line
                    continue
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and not rest.strip(" \t"):
                fence = None
            continue
        if fence is None:
            yield number, line


def local_link(target):
    if target.startswith(("#", "//")):
        return None
    if re.match(r"^[A-Za-z]:[\\/]", target):
        raise Refused(OUTSIDE)
    parsed = urlsplit(target)
    if parsed.scheme:
        return None
    return unquote(re.sub(r"\\([()])", r"\1", parsed.path)) or None


def audit(root, files):
    findings, seen, active = [], set(), []
    ledger = root / "docs/spec/decisions.md"
    checked(root, ledger)
    for path in files:
        if path.suffix.lower() != ".md":
            continue
        relative = path.relative_to(root).as_posix()
        try:
            content = read_text(path)
        except UnicodeDecodeError:
            add(findings, root, path, INVALID)
            continue
        lines = [line.removesuffix("\r") for line in content.removeprefix("\ufeff").removesuffix("\n").split("\n")]
        limit = 80 if relative.startswith("docs/spec/modules/") else LIMITS.get(relative)
        if limit and len(lines) > limit:
            add(findings, root, path, LONG, limit + 1, warning=True)
        if relative.startswith("tasks/active/"):
            active.append(path)
            if DONE.search("\n".join(lines)):
                add(findings, root, path, ACTIVE, warning=True)
        for number, line in document_lines(lines):
            if path == ledger:
                entry = DECISION.match(line)
                if entry:
                    identifier = entry.group(1)
                    if identifier in seen:
                        add(findings, root, path, DUPLICATE, number)
                    seen.add(identifier)
            link_line = re.sub(r"(?<!`)(`+)(?!`).*?\1(?!`)", "", line)
            reference = REFERENCE.match(link_line)
            targets = [next(part for part in match.groups() if part is not None)
                       for match in LINK.finditer(link_line)]
            if reference:
                targets.append(reference.group(1) or reference.group(2))
            for target in targets:
                try:
                    location = local_link(target)
                    linked_path = checked(root, path.parent / location) if location is not None else None
                except Refused as error:
                    raise Refused(str(error), relative, number) from None
                if linked_path is not None and not linked_path.exists():
                    add(findings, root, path, BROKEN, number, identity=digest(target.encode("utf-8")))
    if len(active) > 5:
        add(findings, root, root / "tasks/active", ACTIVE, warning=True)
    return findings


def baseline_filter(root, findings, save):
    path = checked(root, root / BASELINE)
    counts = Counter()
    if path.exists():
        data = load_object(path)
        if not all(re.fullmatch("[0-9a-f]{64}", key) and type(count) is int and count > 0
                   for key, count in data.items()):
            raise Refused(INVALID)
        counts.update(data)
    retained = []
    captured = Counter()
    for item in findings:
        if item["code"] in (BROKEN, LONG):
            key = digest(json.dumps([item["code"], item["path"], item["_identity"]]).encode("utf-8"))
            captured[key] += 1
            if save or captured[key] <= counts[key]:
                continue
        retained.append(item)
    if save:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, captured)
    return retained


def git_env():
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("GIT_") or key == "GIT_CEILING_DIRECTORIES"}
    env.update({"LC_ALL": "C", "GIT_NO_LAZY_FETCH": "1", "GIT_PROTOCOL_FROM_USER": "0"})
    return env


def git_command(*args, config=()):
    return ["git", "--no-optional-locks", "-c", "core.quotepath=false", "-c", "core.fsmonitor=false",
            "-c", "protocol.allow=never", *config, *args]


def git(root, *args, allow_non_repo=False, allow_no_match=False, config=()):
    result = subprocess.run(
        git_command(*args, config=config), cwd=root, env=git_env(),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if result.returncode:
        if allow_no_match and result.returncode == 1 and not result.stderr:
            return b""
        if allow_non_repo and b"not a git repository" in result.stderr:
            return None
        raise RuntimeError
    return result.stdout


def git_paths(raw):
    return [Path(os.fsdecode(name)) for name in raw.split(b"\0") if name]


def project_index(root):
    entries = {}
    for record in git(root, "ls-files", "--stage", "-z", "--", ".").split(b"\0"):
        if not record:
            continue
        metadata, name = record.split(b"\t", 1)
        mode, oid, stage = metadata.split()
        path = checked(root, root / os.fsdecode(name))
        if stage != b"0":
            entries[path] = None
        elif mode != b"160000":
            entries[path] = (mode, oid)
    return entries


def scan_content(findings, root, path, size, read):
    if size > LARGE:
        add(findings, root, path, BIG)
        return
    content = read()
    if len(content) > LARGE:
        add(findings, root, path, BIG)
        return
    line, offset = 1, 0
    for match in SECRETS.finditer(content):
        line += content.count(b"\n", offset, match.start())
        offset = match.start()
        if not findings or (findings[-1]["path"], findings[-1]["line"], findings[-1]["code"]) != (
                path.relative_to(root).as_posix(), line, SECRET):
            add(findings, root, path, SECRET, line)


def scan_index(findings, root, entries):
    with subprocess.Popen(git_command("cat-file", "--batch"), cwd=root, env=git_env(),
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as batch:
        for path, entry in sorted(entries.items()):
            if entry is None:
                continue
            mode, oid = entry
            batch.stdin.write(oid + b"\n")
            batch.stdin.flush()
            header = batch.stdout.readline().split()
            if len(header) != 3 or header[:2] != [oid, b"blob"]:
                raise RuntimeError
            size = int(header[2])
            if size > LARGE:
                add(findings, root, path, BIG)
                # Drain this object in chunks to reach the next header without buffering the blob.
                remaining = size
                while remaining:
                    chunk = batch.stdout.read(min(remaining, 1024 * 1024))
                    if not chunk:
                        raise RuntimeError
                    remaining -= len(chunk)
            else:
                content = batch.stdout.read(size)
                if len(content) != size:
                    raise RuntimeError
                if mode == b"120000":
                    checked(root, path.parent / os.fsdecode(content))
                else:
                    scan_content(findings, root, path, size, lambda: content)
            if batch.stdout.read(1) != b"\n":
                raise RuntimeError
        batch.stdin.close()
        if batch.wait():
            raise RuntimeError


def gate(root, files, worktree):
    findings = []
    in_git = shutil.which("git") and git(root, "rev-parse", "--is-inside-work-tree", allow_non_repo=True) == b"true\n"
    if not in_git or worktree:
        for path in files:
            scan_content(findings, root, path, path.stat().st_size, path.read_bytes)
        return findings, not in_git

    entries = project_index(root)
    options = ("--name-only", "--relative", "--no-ext-diff", "--no-renames", "-z", "--", ".")
    staged = set(git_paths(git(root, "diff", "--cached", *options)))
    # Keep project-defined content filters from launching programs during diff.
    filters = git(root, "config", "--null", "--name-only", "--get-regexp",
                  r"^filter\..*\.(clean|smudge|process|required)$", allow_no_match=True)
    filter_config = []
    for key in filter(None, filters.split(b"\0")):
        setting = os.fsdecode(key)
        filter_config.extend(("-c", setting + ("=false" if setting.endswith(".required") else "=")))
    unstaged = set(git_paths(git(root, "diff", *options, config=filter_config)))
    mismatches = {checked(root, root / path) for path in staged & unstaged}
    for name in staged:
        path = checked(root, root / name)
        if path not in entries and (path.is_file() or path.is_symlink()):
            mismatches.add(path)
    mismatches.update(path for path, entry in entries.items() if entry is None)
    for path in sorted(mismatches):
        add(findings, root, path, MISMATCH)

    scan_index(findings, root, entries)
    return findings, False


def display_path(path):
    return "".join(char if char.isprintable() else "\\x{:02x}".format(ord(char)) for char in path)


def report(args, findings, fallback=False, fatal=0):
    findings.sort(key=lambda item: (item["path"], item["line"] or 0, item["code"]))
    errors = sum(item["severity"] == "error" for item in findings)
    warnings = len(findings) - errors
    status = fatal or int(bool(errors or (args.strict and warnings)))
    if not findings and getattr(args, "quiet", False):
        return status
    shown = findings if args.all else findings[:args.max_findings]
    info = "INFO Git work tree unavailable; checking working files."
    if args.json:
        print(json.dumps({"errors": errors, "warnings": warnings, "exit_code": status,
                          "omitted": len(findings) - len(shown), "info": info if fallback else None,
                          "findings": [{key: value for key, value in item.items() if key != "_identity"}
                                       for item in shown]}, ensure_ascii=True))
        return status
    if fallback:
        print(info)
    for item in shown:
        location = display_path(item["path"])
        if item["line"] is not None:
            location += ":" + str(item["line"])
        print(location + " " + item["code"])
    if findings and not fatal:
        print("CAELORA errors={} warnings={} omitted={}".format(errors, warnings, len(findings) - len(shown)))
    elif not findings:
        print("CAELORA OK")
    return status


def positive_limit(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive finding limit")
    return number


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "CAELORA invalid arguments; use --help.\n")


def parser():
    command = Parser(prog="caelora_sdd.py", description=__doc__)
    sub = command.add_subparsers(dest="command", required=True)
    for name in ("init", "uninstall", "audit", "gate"):
        child = sub.add_parser(name)
        child.add_argument("--root", type=Path, default=Path("."))
        if name == "init":
            child.add_argument("--lang", choices=("en", "zh"), default="en")
            child.add_argument("--no-claude-bridge", action="store_true")
            child.add_argument("--upgrade", action="store_true")
        if name in ("audit", "gate"):
            child.add_argument("--strict", action="store_true")
            child.add_argument("--max-findings", type=positive_limit, default=15)
            child.add_argument("--all", action="store_true")
            child.add_argument("--json", action="store_true")
        if name == "audit":
            child.add_argument("--save-baseline", action="store_true")
        if name == "gate":
            child.add_argument("--worktree", action="store_true")
            child.add_argument("--quiet", action="store_true")
    return command


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if not supported_version(sys.version_info):
        print("CAELORA requires Python 3.9 or newer.")
        return 2
    args = parser().parse_args(argv)
    try:
        root = args.root.resolve()
        if not root.is_dir():
            raise Refused(INVALID)
        if args.command == "init":
            install(root, args)
            return 0
        if args.command == "uninstall":
            uninstall(root)
            return 0
        files = walk_files(root)
        findings = baseline_filter(root, audit(root, files), getattr(args, "save_baseline", False))
        fallback = False
        if args.command == "gate":
            safety, fallback = gate(root, files, args.worktree)
            findings.extend(safety)
        return report(args, findings, fallback)
    except Refused as error:
        code, status = str(error), 2
        path, line = error.path, error.line
    except Exception:
        code, status = INTERNAL, 3
        path, line = ".", None
    if hasattr(args, "strict"):
        return report(args, [{"path": path, "line": line, "severity": "error", "code": code}], fatal=status)
    print(code)
    return status


SNIPPETS = {
    'en': """<!-- caelora-sdd:start -->
## Specs and tasks

Start with `docs/spec/index.md`, `docs/spec/decisions.md`, and the current card in `tasks/active/`. Read the relevant module card first (80 lines max). If it is missing, incomplete, or conflicts with observed behavior, read the relevant implementation and update the card when done. Open archives only when needed.

Before finishing, run `python3 .caelora/caelora_sdd.py gate` or, on Windows, `py -3 .caelora/caelora_sdd.py gate` from the project root.
<!-- caelora-sdd:end -->
""",
    'zh': """<!-- caelora-sdd:start -->
先读 `docs/spec/index.md`、`docs/spec/decisions.md`、当前任务卡和模块卡。缺卡或有矛盾就定向读源码并更卡。

在项目根目录运行 `python3 .caelora/caelora_sdd.py gate`，Windows 用 `py -3 .caelora/caelora_sdd.py gate`。
<!-- caelora-sdd:end -->
""",
}

STARTERS = {
    'docs/spec/index.md': """# Spec index

Keep this page at 60 lines or fewer. Place module cards in `docs/spec/modules/<slug>.md` and link one card per active module below.

- [Decisions](decisions.md)
""",
    'docs/spec/decisions.md': """# Decisions

Keep this ledger at 120 lines or fewer. Start identifiers at DEC-001 and increment without reusing retired numbers. Move superseded entries to `docs/spec/history/` and link their replacements.

<!-- Entry format: identifier, date, choice, reason, consequences. -->
""",
    'tasks/todo.md': """# Current tasks

Keep `tasks/todo.md` at 60 lines or fewer. Link one short card per current task in `tasks/active/`. Move finished cards to `tasks/history/`.

Keep troubleshooting notes in `tasks/debug.md` and lessons in `tasks/lessons.md`. Keep short notes on recurring pitfalls and delete obsolete entries.

<!-- Entry format: task title, link to card, next action. -->
""",
    'tasks/debug.md': """# Debug notes

Record a reproducible symptom and the check that confirms the fix.
""",
    'tasks/lessons.md': """# Lessons

Keep short notes on recurring pitfalls and delete obsolete entries.
""",
}

if __name__ == "__main__":
    sys.exit(main())
