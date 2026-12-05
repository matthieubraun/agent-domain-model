"""The engine of the domain model. Standard library + PyYAML + jsonschema only.

Three layers (docs/course/02-concepts.md):
  ontology  domain/modules/<module>/schema.yaml   classes, attributes, enums (a subset of LinkML)
  schema    Schema.json_schema()                  the same, compiled to JSON Schema 2020-12
  catalog   domain/catalog/*.yaml + each module's rules.yaml and actions.yaml: the instances

A data file maps a class name to a list of instances. The engine checks their form against the
compiled schema, registers them (with the objects written inside them), resolves the references,
lets each module derive facts, then runs the checks that the modules' checks.py register under the
id of their rule.
"""
from __future__ import annotations

import datetime
import getpass
import os
import importlib.util
import re
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Iterator

import yaml
from jsonschema import Draft202012Validator

DOMAIN = Path(__file__).resolve().parent
MODULES_DIR = DOMAIN / "modules"
CATALOG_DIR = DOMAIN / "catalog"


def _workspace() -> Path:
    """The folder the catalog's relative paths start from: the workspace the agent works in.
    DOMAIN_WORKSPACE wins, then "workspace:" in domain.yaml (relative to this repository)."""
    if os.environ.get("DOMAIN_WORKSPACE"):
        return Path(os.environ["DOMAIN_WORKSPACE"]).expanduser()
    config = DOMAIN.parent / "domain.yaml"
    folder = (yaml.safe_load(config.read_text(encoding="utf-8")) or {}).get("workspace") if config.exists() else None
    return (DOMAIN.parent / (folder or "..")).expanduser().resolve()


APPS_ROOT = _workspace()

BUILTIN_TYPES = {
    "string": {"type": "string"},
    "integer": {"type": "integer"},
    "boolean": {"type": "boolean"},
    "date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
}
# The subset of LinkML we accept: anything else is refused, so the files stay readable by LinkML.
SCHEMA_KEYS = {"id", "name", "title", "description", "prefixes", "default_prefix", "default_range",
               "imports", "classes", "enums"}
CLASS_KEYS = {"is_a", "abstract", "description", "attributes"}
SLOT_KEYS = {"range", "required", "multivalued", "identifier", "inlined", "inlined_as_list",
             "pattern", "minimum_value", "maximum_value", "description"}
ENUM_KEYS = {"description", "permissible_values"}
PV_KEYS = {"description", "meaning"}
STRUCTURE_RULES = ("schema", "ids-unique", "references")


class SchemaError(Exception):
    """The ontology itself is broken (not the catalog)."""


# ---------------------------------------------------------------------------------------- ontology

@dataclass
class Slot:
    name: str
    owner: str
    range: str
    required: bool = False
    multivalued: bool = False
    identifier: bool = False
    inlined: bool = False
    pattern: str | None = None
    minimum: int | None = None
    maximum: int | None = None
    description: str = ""


@dataclass
class ClassDef:
    name: str
    module: str
    is_a: str | None
    abstract: bool
    description: str
    own: dict[str, Slot]
    slots: dict[str, Slot] = field(default_factory=dict)  # inherited first, then own

    @property
    def identifier(self) -> str | None:
        return next((s.name for s in self.slots.values() if s.identifier), None)


def _import_name(entry: str) -> str | None:
    """"../core/schema" -> "core"; "linkml:types" -> None (built in)."""
    if entry.startswith("linkml:"):
        return None
    path = Path(entry)
    return path.parent.name or path.name


class Schema:
    """The ontology: every module of modules_dir, in import order."""

    def __init__(self, modules_dir: Path = MODULES_DIR):
        raw: dict[str, dict] = {}
        self.module_dirs: dict[str, Path] = {}
        for path in sorted(Path(modules_dir).glob("*/schema.yaml")):
            doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            name = doc.get("name")
            if name != path.parent.name:
                raise SchemaError(f"{path}: name '{name}' differs from its folder '{path.parent.name}'")
            if unknown := set(doc) - SCHEMA_KEYS:
                raise SchemaError(f"{path}: keys outside the LinkML subset: {sorted(unknown)}")
            raw[name] = doc
            self.module_dirs[name] = path.parent
        if not raw:
            raise SchemaError(f"no module in {modules_dir}")
        self.imports = {m: [i for i in map(_import_name, doc.get("imports", [])) if i] for m, doc in raw.items()}
        self.modules = self._order()
        self.classes: dict[str, ClassDef] = {}
        self.enums: dict[str, list[str]] = {}
        self.enum_module: dict[str, str] = {}
        for module in self.modules:
            self._read(module, raw[module])
        self._inherit()
        self._check_ranges()

    # -- loading

    def _order(self) -> list[str]:
        order: list[str] = []
        state: dict[str, str] = {}

        def visit(m: str, chain: list[str]) -> None:
            if state.get(m) == "done":
                return
            if state.get(m) == "busy":
                raise SchemaError(f"imports en boucle : {' → '.join(chain + [m])}")
            if m not in self.imports:
                raise SchemaError(f"unknown imported module: {m} (from {chain[-1] if chain else '?'})")
            state[m] = "busy"
            for dep in self.imports[m]:
                visit(dep, chain + [m])
            state[m] = "done"
            order.append(m)

        for m in sorted(self.imports):
            visit(m, [])
        return order

    def visible(self, module: str) -> set[str]:
        """The module and everything it imports, directly or not."""
        seen, todo = set(), [module]
        while todo:
            m = todo.pop()
            if m not in seen:
                seen.add(m)
                todo.extend(self.imports.get(m, []))
        return seen

    def _read(self, module: str, doc: dict) -> None:
        default_range = doc.get("default_range", "string")
        for name, spec in (doc.get("enums") or {}).items():
            if name in self.enums or name in self.classes:
                raise SchemaError(f"{module}: '{name}' already defined")
            if unknown := set(spec or {}) - ENUM_KEYS:
                raise SchemaError(f"{module}.{name}: unknown keys {sorted(unknown)}")
            values = (spec or {}).get("permissible_values") or {}
            for value, pv in values.items():
                if unknown := set(pv or {}) - PV_KEYS:  # e.g. a comma that split a description
                    raise SchemaError(f"{module}.{name}.{value}: unknown keys {sorted(unknown)}")
            self.enums[name] = [str(v) for v in values]
            self.enum_module[name] = module
        for name, spec in (doc.get("classes") or {}).items():
            spec = spec or {}
            if name in self.classes or name in self.enums:
                raise SchemaError(f"{module}: '{name}' already defined")
            if unknown := set(spec) - CLASS_KEYS:
                raise SchemaError(f"{module}.{name}: unknown keys {sorted(unknown)}")
            own = {}
            for slot_name, s in (spec.get("attributes") or {}).items():
                s = s or {}
                if unknown := set(s) - SLOT_KEYS:
                    raise SchemaError(f"{module}.{name}.{slot_name}: unknown keys {sorted(unknown)}")
                own[slot_name] = Slot(
                    name=slot_name, owner=name, range=s.get("range", default_range),
                    required=bool(s.get("required") or s.get("identifier")),
                    multivalued=bool(s.get("multivalued")), identifier=bool(s.get("identifier")),
                    inlined=bool(s.get("inlined") or s.get("inlined_as_list")),
                    pattern=s.get("pattern"), minimum=s.get("minimum_value"),
                    maximum=s.get("maximum_value"), description=str(s.get("description", "")))
            self.classes[name] = ClassDef(name, module, spec.get("is_a"), bool(spec.get("abstract")),
                                          str(spec.get("description", "")), own)

    def _inherit(self) -> None:
        for c in self.classes.values():
            if c.is_a and c.is_a not in self.classes:
                raise SchemaError(f"{c.name}: unknown is_a '{c.is_a}'")
            if c.is_a and self.classes[c.is_a].module not in self.visible(c.module):
                raise SchemaError(f"{c.name}: is_a {c.is_a}, from a module '{c.module}' does not import")
        for c in self.classes.values():
            slots: dict[str, Slot] = {}
            for ancestor in reversed(self.lineage(c.name)):
                for s in self.classes[ancestor].own.values():
                    if s.name in slots:
                        raise SchemaError(f"{ancestor}.{s.name} redefines an inherited attribute")
                    slots[s.name] = s
            c.slots = slots

    def _check_ranges(self) -> None:
        for c in self.classes.values():
            for s in c.own.values():
                if s.range in BUILTIN_TYPES:
                    continue
                home = self.classes[s.range].module if s.range in self.classes else self.enum_module.get(s.range)
                if home is None:
                    raise SchemaError(f"{c.name}.{s.name}: unknown range '{s.range}'")
                if home not in self.visible(c.module):
                    raise SchemaError(f"{c.name}.{s.name}: {s.range} comes from a module not imported ({home})")

    # -- questions

    def lineage(self, name: str) -> list[str]:
        """The class, its parent, …, the root."""
        out = []
        while name:
            if name in out:
                raise SchemaError(f"is_a en boucle : {out}")
            out.append(name)
            name = self.classes[name].is_a
        return out

    def is_subclass(self, name: str, ancestor: str) -> bool:
        return name in self.classes and ancestor in self.lineage(name)

    def family(self, name: str) -> str:
        """Ids are unique within a family: the ancestor just under the root (Thing)."""
        line = self.lineage(name)
        return line[-2] if len(line) >= 2 else line[-1]

    def top_level_classes(self) -> list[str]:
        return [c.name for c in self.classes.values() if not c.abstract and c.identifier]

    # -- the middle layer

    def json_schema(self) -> dict:
        defs: dict[str, dict] = {}
        for c in self.classes.values():
            props = {s.name: self._slot_schema(s) for s in c.slots.values()}
            d: dict = {"type": "object", "properties": props, "additionalProperties": False}
            if required := [s.name for s in c.slots.values() if s.required]:
                d["required"] = required
            if c.description:
                d["description"] = c.description
            defs[c.name] = d
        for name, values in self.enums.items():
            defs[name] = {"enum": values}
        return {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": "https://example.org/agent-domain-model/catalog.schema.json",
            "description": "A catalog file: a list of instances per class.",
            "type": "object",
            "properties": {c: {"type": "array", "items": {"$ref": f"#/$defs/{c}"}}
                           for c in self.top_level_classes()},
            "additionalProperties": False,
            "$defs": defs,
        }

    def _slot_schema(self, s: Slot) -> dict:
        if s.range in BUILTIN_TYPES:
            item = dict(BUILTIN_TYPES[s.range])
        elif s.range in self.enums:
            item = {"$ref": f"#/$defs/{s.range}"}
        else:
            target = self.classes[s.range]
            if s.inlined or target.identifier is None:
                item = {"$ref": f"#/$defs/{s.range}"}
            else:  # a reference: the id of an instance of that class
                id_slot = target.slots[target.identifier]
                item = {"type": "string", "description": f"id d'un(e) {s.range}"}
                if id_slot.pattern:
                    item["pattern"] = id_slot.pattern
        if s.pattern:
            item["pattern"] = s.pattern
        if s.minimum is not None:
            item["minimum"] = s.minimum
        if s.maximum is not None:
            item["maximum"] = s.maximum
        if s.description:
            item["description"] = s.description
        return {"type": "array", "items": item} if s.multivalued else item


# ----------------------------------------------------------------------------------------- catalog

@dataclass
class Finding:
    rule: str
    subject: str
    message: str
    severity: str = "error"
    file: str = ""


@dataclass(eq=False)
class Instance:
    cls: str
    data: dict
    file: str
    parent: Instance | None = None
    children: dict = field(default_factory=dict)   # slot → Instance | [Instance]: objects written inside
    links: dict = field(default_factory=dict)      # slot → Instance | [Instance] | None: references
    derived: dict = field(default_factory=dict)    # facts added by the modules' derivations

    @property
    def id(self) -> str | None:
        return self.data.get("id")

    @property
    def ref(self) -> str:
        if self.id is not None:
            return f"{self.cls}:{self.id}"
        return f"{self.parent.ref} › {self.cls}" if self.parent else self.cls

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def follow(self, path: str):
        """"service.runs_as" -> the Account; a plain value at the end of the path is returned as is."""
        cur = self
        for part in path.split("."):
            if not isinstance(cur, Instance):
                return None
            if part in cur.children:
                cur = cur.children[part]
            elif part in cur.links:
                cur = cur.links[part]
            else:
                cur = cur.data.get(part)
        return cur

    def many(self, path: str) -> list:
        value = self.follow(path)
        return [] if value is None else value if isinstance(value, list) else [value]

    def __repr__(self) -> str:
        return f"<{self.ref}>"


def _plain(value):
    """YAML gives dates as date objects; the schema wants strings."""
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    return value


def load_docs(schema: Schema, catalog_dir: Path = CATALOG_DIR) -> tuple[dict[str, dict], dict[str, str]]:
    """Every data file: each module's rules.yaml and actions.yaml, then the catalog."""
    paths = []
    for module in schema.modules:
        paths += [schema.module_dirs[module] / f for f in ("rules.yaml", "actions.yaml")]
    paths += sorted(Path(catalog_dir).glob("*.yaml"))
    docs, texts = {}, {}
    for path in paths:
        if path.exists():
            name = _short(path)
            texts[name] = path.read_text(encoding="utf-8")
            docs[name] = _plain(yaml.safe_load(texts[name]) or {})
    return docs, texts


def _short(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(DOMAIN.parent))
    except ValueError:
        return str(path)


def _where(doc: dict, path: list) -> str:
    if not path:
        return "(fichier)"
    if len(path) < 2 or not isinstance(doc.get(path[0]), list):
        return str(path[0])
    try:
        top = doc[path[0]][path[1]]
        subject = f"{path[0]}:{top.get('id', path[1])}"
    except (IndexError, AttributeError, TypeError):
        subject = f"{path[0]}[{path[1]}]"
    rest = ".".join(str(p) for p in path[2:])
    return f"{subject} › {rest}" if rest else subject


def _readable(error) -> str:
    v, inst = error.validator, error.instance
    if v == "required":
        m = re.search(r"'([^']+)' is a required property", error.message)
        return f"required field missing: {m.group(1) if m else error.message}"
    if v == "additionalProperties":
        tail = error.message.split("(", 1)[-1]
        names = ", ".join(re.findall(r"'([^']+)'", tail))
        if not error.absolute_path:
            return f"unknown or abstract class: {names}"
        return f"unknown field: {names}"
    if v == "enum":
        return f"'{inst}' is not allowed; values: {', '.join(map(str, error.validator_value))}"
    if v == "pattern":
        return f"'{inst}' does not match the pattern {error.validator_value}"
    if v == "type":
        return f"'{inst}' should be of type {error.validator_value}"
    if v == "minimum":
        return f"{inst} is below the minimum {error.validator_value}"
    if v == "maximum":
        return f"{inst} is above the maximum {error.validator_value}"
    return error.message


class Catalog:
    """The instances of every data file, checked for form, registered, linked."""

    def __init__(self, schema: Schema, docs: dict[str, dict], texts: dict[str, str] | None = None):
        self.schema = schema
        self.docs = docs
        self.texts = texts if texts is not None else {f: yaml.safe_dump(d, allow_unicode=True) for f, d in docs.items()}
        self.instances: list[Instance] = []   # with an id
        self.values: list[Instance] = []      # value objects (no id), e.g. an Endpoint
        self.index: dict[tuple[str, str], Instance] = {}
        self.incoming: dict[Instance, list[tuple[Instance, str]]] = defaultdict(list)
        self.findings: list[Finding] = []
        validator = Draft202012Validator(schema.json_schema())
        for file, doc in docs.items():
            if not isinstance(doc, dict):
                self.findings.append(Finding("schema", "(file)", "the file must map class names to lists", file=file))
                continue
            errors = sorted(validator.iter_errors(doc), key=lambda e: [str(p) for p in e.absolute_path])
            for e in errors:
                self.findings.append(Finding("schema", _where(doc, list(e.absolute_path)), _readable(e), file=file))
            if errors:
                continue  # never reason on malformed data
            for cls, items in doc.items():
                for item in items:
                    self._build(cls, item, file, None)
        self._resolve()

    def _build(self, cls: str, data: dict, file: str, parent: Instance | None) -> Instance:
        inst = Instance(cls, data, file, parent)
        cdef = self.schema.classes[cls]
        if cdef.identifier:
            self.instances.append(inst)
            key = (self.schema.family(cls), inst.id)
            if key in self.index:
                other = self.index[key]
                self.findings.append(Finding("ids-unique", inst.ref, f"id already taken by {other.ref} ({other.file})", file=file))
            else:
                self.index[key] = inst
        else:
            self.values.append(inst)
        for slot in cdef.slots.values():
            if slot.name not in data or slot.range not in self.schema.classes:
                continue
            target = self.schema.classes[slot.range]
            if not (slot.inlined or target.identifier is None):
                continue
            value = data[slot.name]
            if slot.multivalued:
                inst.children[slot.name] = [self._build(slot.range, v, file, inst) for v in value]
            else:
                inst.children[slot.name] = self._build(slot.range, value, file, inst)
        return inst

    def _resolve(self) -> None:
        for inst in self.instances + self.values:
            for slot in self.schema.classes[inst.cls].slots.values():
                if slot.name not in inst.data or slot.range not in self.schema.classes:
                    continue
                target = self.schema.classes[slot.range]
                if slot.inlined or target.identifier is None:
                    continue
                raw = inst.data[slot.name]
                found = []
                for rid in (raw if slot.multivalued else [raw]):
                    hit = self.index.get((self.schema.family(slot.range), rid))
                    if hit is None:
                        msg = f"{slot.name}: '{rid}' does not exist (a {slot.range} was expected)"
                    elif not self.schema.is_subclass(hit.cls, slot.range):
                        msg = f"{slot.name}: '{rid}' is a {hit.cls}, not a {slot.range}"
                    else:
                        found.append(hit)
                        self.incoming[hit].append((inst, slot.name))
                        continue
                    self.findings.append(Finding("references", inst.ref, msg, file=inst.file))
                inst.links[slot.name] = found if slot.multivalued else (found[0] if found else None)

    def find(self, id_: str) -> list[Instance]:
        return [i for i in self.instances if i.id == id_]


# ------------------------------------------------------------------------------------------ checks

@dataclass
class Check:
    rule: str
    level: str
    fn: Callable
    module: str


CHECKS: dict[str, Check] = {}
DERIVATIONS: list[tuple[str, Callable]] = []
_loading: str | None = None


def check(rule: str, level: str = "catalog"):
    """Register the function that checks a rule (its id in rules.yaml). It yields (subject, message)."""
    def register(fn: Callable) -> Callable:
        module = _loading or fn.__module__
        if rule in CHECKS and CHECKS[rule].module != module:
            raise SchemaError(f"rule '{rule}' is checked by two modules ({CHECKS[rule].module}, {module})")
        CHECKS[rule] = Check(rule, level, fn, module)
        return fn
    return register


def derive(fn: Callable) -> Callable:
    """Register an inference: it adds facts (Instance.derived) before the checks run."""
    DERIVATIONS.append((_loading or fn.__module__, fn))
    return fn


VIEWS: dict[str, Callable] = {}


def view(name: str):
    """Register a view: a text the catalog produces for a guide ("domain sync" writes it)."""
    def register(fn: Callable) -> Callable:
        if name in VIEWS and VIEWS[name].__module__ != fn.__module__:
            raise SchemaError(f"view '{name}' is defined by two modules")
        VIEWS[name] = fn
        return fn
    return register


def load_checks(schema: Schema) -> None:
    """Load each module's checks.py and views.py, in import order."""
    global _loading
    CHECKS.clear()
    DERIVATIONS.clear()
    VIEWS.clear()
    for module in schema.modules:
        for kind in ("checks", "views"):
            path = schema.module_dirs[module] / f"{kind}.py"
            if not path.exists():
                continue
            spec = importlib.util.spec_from_file_location(f"{kind}_{module}", path)
            code = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = code  # so tests and tools can reach its helpers
            _loading = module
            try:
                spec.loader.exec_module(code)
            finally:
                _loading = None


# ------------------------------------------------------------------------------------------ guides

def _block(name: str) -> re.Pattern:
    return re.compile(rf"(<!-- domain:{re.escape(name)} -->\n)(.*?)(<!-- /domain:{re.escape(name)} -->)", re.S)


def guide_file(ctx: "Context", guide: Instance) -> Path:
    """The file to read or write: the versioned original when the guide is a copy or a link."""
    return ctx.path(guide.get("source") or guide.get("path"))


def stale_views(ctx: "Context", guide: Instance, text: str) -> Iterator[tuple[str, str | None]]:
    """(view, problem) for each view of the guide whose block is missing or out of date."""
    for name in guide.get("views", []):
        if name not in VIEWS:
            yield name, f"unknown view '{name}'"
            continue
        m = _block(name).search(text)
        if m is None:
            yield name, f"markers missing: <!-- domain:{name} --> … <!-- /domain:{name} -->"
        elif m.group(2) != VIEWS[name](ctx).rstrip("\n") + "\n":
            yield name, None


def sync_guides(ctx: "Context") -> list[str]:
    """Rewrite the generated blocks of every guide; never a byte outside the markers."""
    changed = []
    for guide in ctx.all("Guide"):
        if not guide.get("views"):
            continue
        path = guide_file(ctx, guide)
        text = path.read_text(encoding="utf-8")
        new = text
        for name, problem in stale_views(ctx, guide, text):
            if problem:
                raise ValueError(f"{guide.ref} ({path}) : {problem}")
            body = VIEWS[name](ctx).rstrip("\n") + "\n"
            new = _block(name).sub(lambda m: m.group(1) + body + m.group(3), new, count=1)
            changed.append(f"{path} › {name}")
        if new != text:
            path.write_text(new, encoding="utf-8")
    return changed


def sudo_programs(command: str) -> set[str]:
    """The programs a command runs with sudo: "sudo publish-app 8101" -> {"publish-app"}."""
    flags = r"(?:-[ugCDhpTU]\s+\S+\s+|-\S+\s+)*"  # -u someone, -n…
    return {Path(m).name for m in re.findall(rf"\bsudo\s+{flags}([^\s;&|]+)", command or "")}


def _run(cmd: list[str], cwd: Path | None = None) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, cwd=cwd)
        return r.returncode, r.stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


class Context:
    """What a check sees: the catalog, a few helpers, and the way to the real server (live)."""

    def __init__(self, catalog: Catalog, apps_root: Path = APPS_ROOT, home: Path | None = None,
                 run: Callable = _run, user: str | None = None):
        self.catalog = catalog
        self.schema = catalog.schema
        self.apps_root = Path(apps_root)
        self.home = Path(home) if home else Path.home()
        self.run = run
        self.user = user or getpass.getuser()

    def all(self, cls: str) -> list[Instance]:
        return [i for i in self.catalog.instances if self.schema.is_subclass(i.cls, cls)]

    def get(self, cls: str, id_: str) -> Instance | None:
        hit = self.catalog.index.get((self.schema.family(cls), id_))
        return hit if hit and self.schema.is_subclass(hit.cls, cls) else None

    def agent_accounts(self) -> set[str]:
        return {acc.id for actor in self.all("Actor") if actor.get("kind") == "agent"
                for acc in actor.many("accounts")}

    def agent_sudo_programs(self) -> set[str]:
        out = set()
        for acc_id in self.agent_accounts():
            acc = self.get("Account", acc_id)
            out |= {Path(c).name for c in (acc.get("sudo_commands", []) if acc else [])}
        return out

    def readers(self, inst: Instance) -> set[str]:
        return set(inst.get("readable_by", [])) | set(inst.derived.get("readable_by", set()))

    def path(self, p: str) -> Path:
        if p.startswith("~/"):
            return self.home / p[2:]
        path = Path(p)
        return path if path.is_absolute() else self.apps_root / path


# ------------------------------------------------------------------------------------------ report

@dataclass
class Report:
    findings: list[Finding]
    exempted: list[tuple[Finding, Instance]]
    ran: list[str]

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "warning"]

    def rules(self, severity: str | None = None) -> set[str]:
        return {f.rule for f in self.findings if severity is None or f.severity == severity}


class Model:
    """The ontology, its checks and the catalog, loaded together."""

    def __init__(self, modules_dir: Path = MODULES_DIR, catalog_dir: Path = CATALOG_DIR,
                 docs: dict[str, dict] | None = None, texts: dict[str, str] | None = None):
        self.schema = Schema(modules_dir)
        load_checks(self.schema)
        if docs is None:
            docs, texts = load_docs(self.schema, catalog_dir)
        self.catalog = Catalog(self.schema, docs, texts)

    @property
    def broken(self) -> bool:
        return any(f.rule in STRUCTURE_RULES for f in self.catalog.findings)

    def context(self, **context) -> Context:
        """A context with the derived facts in place (for the checks, the views, the commands)."""
        ctx = Context(self.catalog, **context)
        if not self.broken:
            for _module, fn in DERIVATIONS:
                fn(ctx)
        return ctx

    def validate(self, live: bool = False, only: set[str] | None = None, **context) -> Report:
        """Every rule (or only some), on the catalog alone or also on the server (live)."""
        findings = list(self.catalog.findings)
        if self.broken:
            return Report(findings, [], [])  # the rules would reason on broken data
        ctx = self.context(**context)
        if only is None:
            findings += self._meta(ctx, live)
        rules = {r.id: r for r in ctx.all("Rule")}
        ran = []
        for rule_id, chk in CHECKS.items():
            rule = rules.get(rule_id)
            if rule is None or (chk.level == "live" and not live) or (only is not None and rule_id not in only):
                continue
            ran.append(rule_id)
            severity = rule.get("severity", "error")
            try:
                for subject, message in chk.fn(ctx):
                    findings.append(Finding(rule_id, subject, message, severity, rule.file))
            except Exception as e:  # a broken check must not pass for a valid catalog
                findings.append(Finding(rule_id, "(check)", f"crashed: {e!r}", "error", rule.file))
        return self._exempt(ctx, findings, ran)

    def _meta(self, ctx: Context, live: bool) -> Iterator[Finding]:
        """The model checks itself: every rule says how it holds, and that is true."""
        rules = ctx.all("Rule")
        ids = {r.id for r in rules}
        for rule_id, chk in CHECKS.items():
            if rule_id not in ids:
                yield Finding("meta", rule_id, f"a check without a rule (modules/{chk.module}/checks.py)")
        for r in rules:
            how = r.get("enforcement")
            if how == "checked" and r.id not in CHECKS and not r.get("checked_by"):
                yield Finding("meta", r.ref, "says 'checked' but no check is registered", file=r.file)
            if r.id in CHECKS and how not in ("checked", "locked"):
                yield Finding("meta", r.ref, f"checked by code but says '{how}'", file=r.file)
            if r.id in CHECKS and r.get("level", "catalog") != CHECKS[r.id].level:
                yield Finding("meta", r.ref, f"level '{r.get('level', 'catalog')}' differs from its check's ({CHECKS[r.id].level})", file=r.file)
            if how == "schema":
                yield from self._meta_schema_rule(r)
            # checked_by: relative to this repository (the model's own code), else to the workspace
            if live and r.get("checked_by") and not (DOMAIN.parent / r.get("checked_by")).exists() \
                    and not ctx.path(r.get("checked_by")).exists():
                yield Finding("meta", r.ref, f"checked_by not found: {r.get('checked_by')}", file=r.file)
        for inst in rules + ctx.all("Action"):
            target = (inst.get("applies_to") or "").split(":")[0]
            if target and target not in self.schema.classes:
                yield Finding("meta", inst.ref, f"applies_to: unknown class '{target}'", file=inst.file)

    def _meta_schema_rule(self, r: Instance) -> Iterator[Finding]:
        where = r.get("constrains") or ""
        cls, _, attr = where.partition(".")
        slot = self.schema.classes.get(cls, ClassDef("", "", None, False, "", {})).slots.get(attr)
        if slot is None:
            yield Finding("meta", r.ref, f"constrains '{where}': unknown attribute", file=r.file)
        elif not (slot.pattern or slot.range in self.schema.enums or slot.minimum is not None
                  or slot.maximum is not None or slot.required):
            yield Finding("meta", r.ref, f"'{where}' carries no constraint of form", file=r.file)

    def _exempt(self, ctx: Context, findings: list[Finding], ran: list[str]) -> Report:
        exemptions = {(e.get("rule"), e.get("subject")): e for e in ctx.all("Exemption")}
        kept, exempted, used = [], [], set()
        for f in findings:
            e = exemptions.get((f.rule, f.subject))
            if e is None:
                kept.append(f)
            else:
                exempted.append((f, e))
                used.add(e.id)
        for (rule, subject), e in exemptions.items():
            if rule in ran and e.id not in used:
                kept.append(Finding("meta", e.ref, f"unused exception: {rule} no longer reports {subject}", "warning", e.file))
        return Report(kept, exempted, ran)


def describe(inst: Instance, catalog: Catalog) -> Iterable[str]:
    """A readable view of one entry: its data, what it points to, who points to it."""
    yield f"{inst.ref}   ({inst.file})"
    if inst.parent:
        yield f"  dans : {inst.parent.ref}"
    yield from ("  " + line for line in yaml.safe_dump(inst.data, allow_unicode=True, sort_keys=False).splitlines())
    for key, value in inst.derived.items():
        yield f"  derived · {key}: {', '.join(sorted(value)) if isinstance(value, set) else value}"
    for src, slot in catalog.incoming.get(inst, []):
        yield f"  ← {src.ref} ({slot})"


def module_of(inst: Instance) -> str:
    """The module a rule or an action comes from (by its file), or "catalog"."""
    m = re.search(r"modules/([^/]+)/", inst.file)
    return m.group(1) if m else "catalog"


def parts(inst: Instance) -> Iterator[Instance]:
    """The entry and every object written inside it."""
    yield inst
    for child in inst.children.values():
        for c in child if isinstance(child, list) else [child]:
            yield from parts(c)


def rules_for(ctx: Context, inst: Instance) -> list[Instance]:
    """The rules whose applies_to names the class of the entry or of one of its parts."""
    targets = {(cls, None) for p in parts(inst) for cls in ctx.schema.lineage(p.cls)}
    targets |= {(p.cls, p.id) for p in parts(inst)}
    out = []
    for rule in ctx.all("Rule"):
        cls, _, rid = (rule.get("applies_to") or "").partition(":")
        if (cls, None) in targets and not rid or (cls, rid) in targets:
            out.append(rule)
    return sorted(out, key=lambda r: r.get("code", ""))


def describe_type(schema: Schema, name: str) -> Iterable[str]:
    """A class (its lineage and attributes) or an enumeration (its values)."""
    if name in schema.enums:
        yield f"enum {name}   (module {schema.enum_module[name]})"
        values = {}
        path = schema.module_dirs[schema.enum_module[name]] / "schema.yaml"
        spec = (yaml.safe_load(path.read_text(encoding="utf-8")).get("enums") or {}).get(name) or {}
        values = spec.get("permissible_values") or {}
        for value in schema.enums[name]:
            yield f"  {value:<16} {(values.get(value) or {}).get('description', '')}"
        return
    c = schema.classes[name]
    yield f"classe {name}   (module {c.module}) · {' → '.join(schema.lineage(name))}" + ("   abstraite" if c.abstract else "")
    if c.description:
        yield f"  {c.description}"
    for s in c.slots.values():
        flags = "".join([" *" if s.required else "", " [liste]" if s.multivalued else "",
                         " (written inside)" if s.inlined else ""])
        origin = "" if s.owner == name else f"  ← {s.owner}"
        yield f"  {s.name:<18} {s.range}{flags}{origin}"



# ------------------------------------------------------------------------------- governed actions

def concerns(ctx: Context, finding: Finding, target: Instance | None) -> bool:
    """Does a finding speak of the target: the entry, one of its parts, its protected services,
    a file of its repo, or a root copy whose source is in its repo?"""
    if target is None:
        return True
    refs = {p.ref for p in parts(target)} | {c.ref for c in target.many("companions")}
    subject = finding.subject
    if any(subject == r or subject.startswith(r + " ›") for r in refs):
        return True
    folder = target.follow("repository.path")
    if folder and (subject == folder or subject.startswith(folder + "/")):
        return True
    if subject.startswith("InstalledCopy:") and folder:
        copy = ctx.get("InstalledCopy", subject.split(":", 1)[1])
        return bool(copy and copy.get("source", "").startswith(folder + "/"))
    return False


def fill(command: str, target: Instance | None) -> str:
    """Replace {id} and {a.path} (any attribute, followed through the entry) with the target's values."""
    if not command or target is None:
        return command or ""

    def value(m: re.Match) -> str:
        path = m.group(1)
        found = target.id if path == "id" else target.follow(path)
        return m.group(0) if found is None or hasattr(found, "ref") else str(found)

    return re.sub(r"\{([\w.]+)\}", value, command)


@dataclass
class Verdict:
    action: Instance
    target: Instance | None
    blocking: list[Finding]
    reminders: list[Instance]   # preconditions that only a careful agent checks (📝)

    @property
    def ok(self) -> bool:
        return not self.blocking


@dataclass
class Pending:
    action: Instance
    target: Instance | None
    subjects: list[str]
    why: str

    @property
    def command(self) -> str:
        return fill(self.action.get("command", ""), self.target)

    @property
    def key(self) -> str:
        return f"{self.action.id}|{','.join(sorted(self.subjects))}"


def owner_of(inst: Instance) -> Instance | None:
    """The app or protected service an object written inside belongs to."""
    while inst is not None and inst.cls not in ("App", "Companion"):
        inst = inst.parent
    return inst


def _can(model: "Model", action_id: str, target_id: str | None = None, live: bool = True, **context) -> Verdict:
    """May this action run now on this entry? Every error that concerns the entry blocks, and so
    does any finding of a rule the action names as a precondition, whatever its severity."""
    ctx = model.context(**context)
    action = ctx.get("Action", action_id)
    if action is None:
        raise ValueError(f"no action '{action_id}'")
    cls, _, only_id = (action.get("applies_to") or "").partition(":")
    target = None
    if target_id is not None:
        hits = [i for i in model.catalog.find(target_id) if not cls or ctx.schema.is_subclass(i.cls, cls)]
        if not hits:
            raise ValueError(f"no entry '{target_id}'" + (f" of class {cls}" if cls else ""))
        target = hits[0]
        if only_id and target.id != only_id:
            raise ValueError(f"{action.ref} only applies to {action.get('applies_to')}")
    report = model.validate(live=live, **context)
    needed = {r.id for r in action.many("preconditions")}
    blocking = [f for f in report.findings
                if (f.rule in STRUCTURE_RULES)
                or (concerns(ctx, f, target) and (f.severity == "error" or f.rule in needed))]
    reminders = [r for r in action.many("preconditions") if r.id not in CHECKS and not r.get("checked_by")]
    return Verdict(action, target, blocking, reminders)


def _pending(model: "Model", **context) -> list[Pending]:
    """The human actions the model requires now: the installer of a root copy that drifted, the
    action that creates a secret that does not exist yet, any human action a failing rule calls for."""
    ctx = model.context(**context)
    humans = [a for a in ctx.all("Action") if a.get("executor") == "human"]
    triggers = {r.id for a in humans for r in a.many("triggered_by")}
    out: dict[tuple[str, str | None], Pending] = {}

    def add(action, target, subject, why):
        item = out.setdefault((action.id, target.id if target else None), Pending(action, target, [], why))
        if subject not in item.subjects:
            item.subjects.append(subject)

    report = model.validate(live=True, only=triggers, **context)
    for f in report.findings:
        if f.rule not in triggers:
            continue
        if f.subject.startswith("InstalledCopy:"):
            copy = ctx.get("InstalledCopy", f.subject.split(":", 1)[1])
            if copy and copy.links.get("installed_by"):
                add(copy.links["installed_by"], None, f.subject, "an installed copy differs from its source")
                continue
        for a in humans:
            if any(r.id == f.rule for r in a.many("triggered_by")):
                add(a, None, f.subject, f.message)
    for secret in ctx.all("Secret"):
        action = secret.links.get("created_with")
        if secret.get("exists") is False and action is not None and action.get("executor") == "human":
            add(action, owner_of(secret), secret.ref, "an expected secret does not exist yet")
    return list(out.values())


Model.can = _can
Model.pending = _pending
