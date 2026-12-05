"""The checks of the core rules (modules/core/rules.yaml). Each one is registered under its rule's id
and yields (subject, message) for every problem it finds. Live checks only read the server."""
import ast
import filecmp
import math
import os
import re
from collections import Counter
from pathlib import Path

from ontology import check, guide_file, stale_views, sudo_programs

SECRET_PATTERNS = [
    (r"ghp_[A-Za-z0-9]{20,}", "GitHub token"),
    (r"github_pat_[A-Za-z0-9_]{20,}", "GitHub token"),
    (r"\bsk-[A-Za-z0-9_-]{20,}", "API key"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key"),
    (r"\bxox[abprs]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS key"),
]
SOURCE = re.compile(r"^(?P<path>[^\s:]+)(?::(?P<start>\d+)(?:-(?P<end>\d+))?)?(?:\s.*)?$")


def _entropy(text: str) -> float:
    counts = Counter(text)
    return -sum(n / len(text) * math.log2(n / len(text)) for n in counts.values())


@check("private-data-not-agent-readable")
def private_data_not_agent_readable(ctx):
    agents = ctx.agent_accounts()
    for ds in ctx.all("DataStore"):
        if ds.get("sensitivity") == "private" and (bad := ctx.readers(ds) & agents):
            yield ds.ref, f"private data readable by an agent account: {', '.join(sorted(bad))}"


@check("agent-no-root")
def agent_no_root(ctx):
    allowed = ctx.agent_sudo_programs()
    for a in ctx.all("Action"):
        if a.get("executor") != "agent":
            continue
        privilege, used = a.get("privilege"), sudo_programs(a.get("command", ""))
        if privilege == "root":
            yield a.ref, "an agent never has root: the executor must be human"
        elif privilege == "sudo_allowed" and not used:
            yield a.ref, "says sudo_allowed, but its command does not use sudo"
        for program in sorted(used - allowed):
            yield a.ref, f"'sudo {program}' is not a command the agent may run"
        if used and privilege != "sudo_allowed":
            yield a.ref, f"uses sudo but says '{privilege}'"


@check("human-action-has-command")
def human_action_has_command(ctx):
    for a in ctx.all("Action"):
        if a.get("executor") == "human" and a.get("privilege") in ("root", "sudo_allowed"):
            if not a.get("command"):
                yield a.ref, "a human root action without the exact command to give"
            if not a.get("via"):
                yield a.ref, "a human action without a place to run it (via)"


@check("installed-copy-by-human")
def installed_copy_by_human(ctx):
    for c in ctx.all("InstalledCopy"):
        act = c.links.get("installed_by")
        if act and (act.get("executor") != "human" or act.get("privilege") != "root"):
            yield c.ref, f"installed by {act.ref}, which is not a human root action"


@check("no-secret-values")
def no_secret_values(ctx):
    for file, text in ctx.catalog.texts.items():
        for number, line in enumerate(text.splitlines(), 1):
            for pattern, what in SECRET_PATTERNS:
                if re.search(pattern, line):
                    yield f"{file}:{number}", f"looks like a {what}: write only its reference"
            for token in re.findall(r"[A-Za-z0-9_+=-]{24,}", line):
                if re.search(r"\d", token) and re.search(r"[A-Za-z]", token) and _entropy(token) >= 4.0:
                    yield f"{file}:{number}", "a long random string: a secret? write only its reference"


@check("secret-origin-known")
def secret_origin_known(ctx):
    for s in ctx.all("Secret"):
        if not s.get("created_by"):
            yield s.ref, "who created it? (human, agent or system)"


# ---------------------------------------------------------------------------------- live (read only)

def _differences(src: Path, dst: Path) -> list[str]:
    if src.is_file():
        return [] if filecmp.cmp(src, dst, shallow=False) else [src.name]
    out = []
    for f in sorted(src.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            other = dst / f.relative_to(src)
            if not other.is_file() or not filecmp.cmp(f, other, shallow=False):
                out.append(str(f.relative_to(src)))
    return out


@check("installed-copy-in-sync", level="live")
def installed_copy_in_sync(ctx):
    for c in ctx.all("InstalledCopy"):
        if c.get("verbatim") is False:
            continue
        src, dst = ctx.path(c.get("source")), Path(c.get("target"))
        act = c.links.get("installed_by")
        todo = f" → for a human: {act.get('command') or act.ref}" if act else ""
        if not src.exists():
            yield c.ref, f"source missing: {c.get('source')}"
        elif not os.access(dst, os.R_OK):
            yield c.ref, f"copy missing or unreadable: {dst}{todo}"
        elif diffs := _differences(src, dst):
            yield c.ref, f"differs from its source ({', '.join(diffs[:3])}){todo}"


@check("sudo-allowlist", level="live")
def sudo_allowlist(ctx):
    agents = ctx.agent_accounts()
    for acc in ctx.all("Account"):
        if acc.id not in agents or acc.get("system") != "unix" or acc.id != ctx.user:
            continue  # sudo -l only tells about the account that runs the validation
        code, out = ctx.run(["sudo", "-n", "-l"])
        if code != 0:
            yield acc.ref, "sudo -n -l failed: cannot check"
            continue
        seen = set()
        for line in out.split("may run the following commands", 1)[-1].splitlines():
            if "NOPASSWD:" in line:
                for cmd in line.split("NOPASSWD:", 1)[1].split(","):
                    if cmd.strip():
                        seen.add(cmd.split()[0])
        declared = set(acc.get("sudo_commands", []))
        for extra in sorted(seen - declared):
            yield acc.ref, f"sudo allows {extra}, which the catalog does not declare"
        for missing in sorted(declared - seen):
            yield acc.ref, f"the catalog declares {missing}, which sudo does not allow"


@check("real-data-locked", level="live")
def real_data_locked(ctx):
    if ctx.user not in ctx.agent_accounts():
        return  # the lock is about the agent's account: run as someone else, it says nothing
    for ds in ctx.all("DataStore"):
        if ds.get("sensitivity") == "private":
            path = ctx.path(ds.get("location"))
            if os.access(path, os.R_OK):  # asks the kernel; reads nothing
                yield ds.ref, f"{path} is readable by {ctx.user}: the lock no longer holds"


@check("repo-clean-pushed", level="live")
def repo_clean_pushed(ctx):
    for p in ctx.all("Project"):
        folder = p.follow("repository.path")
        if not folder or not (ctx.path(folder) / ".git").exists():
            continue
        repo = ctx.path(folder)
        code, out = ctx.run(["git", "-C", str(repo), "status", "--porcelain"])
        for line in out.splitlines() if code == 0 else []:
            yield f"{folder}/{line[3:].strip()}", f"uncommitted ({p.ref})"
        code, out = ctx.run(["git", "-C", str(repo), "rev-list", "--count", "@{u}..HEAD"])
        if code == 0 and out.strip() not in ("", "0"):
            yield p.ref, f"{out.strip()} unpushed commit(s)"


@check("sources-exist", level="live")
def sources_exist(ctx):
    for inst in ctx.all("Thing"):
        for source in inst.get("sources", []):
            m = SOURCE.match(source)
            path = ctx.path(m.group("path")) if m else None
            if path is None or not path.exists():
                yield inst.ref, f"source not found: {source}"
            elif m.group("start") and path.is_file() and os.access(path, os.R_OK):
                lines = len(path.read_text(encoding="utf-8", errors="replace").splitlines())
                last = int(m.group("end") or m.group("start"))
                if last > lines:
                    yield inst.ref, f"{source}: the file has only {lines} lines"


# ---------------------------------------------------------------------------------- guides (live)

@check("generated-views-in-sync", level="live")
def generated_views_in_sync(ctx):
    for guide in ctx.all("Guide"):
        if not guide.get("views"):
            continue
        path = guide_file(ctx, guide)
        if not path.exists():
            yield guide.ref, f"file not found: {path}"
            continue
        for name, problem in stale_views(ctx, guide, path.read_text(encoding="utf-8")):
            yield guide.ref, problem or f"part '{name}' is out of date: domain sync"


@check("guide-rule-refs-exist", level="live")
def guide_rule_refs_exist(ctx):
    codes = {r.get("code") for r in ctx.all("Rule")}
    for guide in ctx.all("Guide"):
        path = guide_file(ctx, guide)
        if not path.exists() or not os.access(path, os.R_OK):
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for code in sorted(set(re.findall(r"\bR\d{2}\b", line)) - codes):
                yield guide.ref, f"{path.name}:{number} cites {code}, which does not exist"


@check("guide-copies-in-sync", level="live")
def guide_copies_in_sync(ctx):
    for guide in ctx.all("Guide"):
        if not guide.get("source"):
            continue
        source, path = ctx.path(guide.get("source")), ctx.path(guide.get("path"))
        if not source.exists():
            yield guide.ref, f"original not found: {guide.get('source')}"
        elif not path.exists():
            yield guide.ref, f"not installed: {guide.get('path')} (a link or copy of {guide.get('source')})"
        elif path.read_bytes() != source.read_bytes():
            yield guide.ref, f"{guide.get('path')} differs from {guide.get('source')}"


# ------------------------------------------------------------------------------- code copies (live)

def _bracketed(text: str, start: int) -> str | None:
    """What is between the bracket at `start` and the one that closes it."""
    opening, closing, depth = text[start], {"[": "]", "{": "}", "(": ")"}[text[start]], 0
    for i in range(start, len(text)):
        if text[i] == opening:
            depth += 1
        elif text[i] == closing:
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    return None


def code_list(text: str, symbol: str, suffix: str) -> list[str] | None:
    """The strings of a list, set or tuple named `symbol` in a source file, or the keys of a dict
    (Python) or of an object (TypeScript). None when the file does not define it."""
    if suffix == ".py":
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return None
        for node in tree.body:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
            value = getattr(node, "value", None)
            if value is None or not any(isinstance(t, ast.Name) and t.id == symbol for t in targets):
                continue
            items = value.keys if isinstance(value, ast.Dict) else getattr(value, "elts", None)
            if items is None:
                return None
            return [i.value for i in items if isinstance(i, ast.Constant) and isinstance(i.value, str)]
        return None
    m = re.search(rf"\b(?:const|let|var)\s+{re.escape(symbol)}\b[^=]*=\s*([\[{{])", text)
    body = _bracketed(text, m.start(1)) if m else None
    if body is None:
        return None
    if m.group(1) == "{":
        return re.findall(r"""(?:^|[,{])\s*["']?([A-Za-z_][\w-]*)["']?\s*:""", body)
    return re.findall(r"""["']([^"']+)["']""", body)


@check("enum-copies-match", level="live")
def enum_copies_match(ctx):
    for copy in ctx.all("EnumCopy"):
        values = ctx.schema.enums.get(copy.get("enum"))
        path = ctx.path(copy.get("file"))
        if values is None:
            yield copy.ref, f"no enum '{copy.get('enum')}' in the ontology"
            continue
        if not path.exists():
            yield copy.ref, f"file not found: {copy.get('file')}"
            continue
        found = code_list(path.read_text(encoding="utf-8"), copy.get("symbol"), path.suffix)
        if found is None:
            yield copy.ref, f"no list '{copy.get('symbol')}' in {copy.get('file')}"
            continue
        missing = [v for v in values if v not in found]
        extra = [v for v in found if v not in values]
        if missing:
            yield copy.ref, f"{copy.get('symbol')} lacks: {', '.join(missing)}"
        if extra:
            yield copy.ref, f"{copy.get('symbol')} has more: {', '.join(extra)}"
