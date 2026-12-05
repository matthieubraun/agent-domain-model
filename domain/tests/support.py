"""Shared helpers: the real catalog as plain data, to copy and break on purpose."""
import copy
import sys
from pathlib import Path

DOMAIN = Path(__file__).resolve().parents[1]
if str(DOMAIN) not in sys.path:
    sys.path.insert(0, str(DOMAIN))

from ontology import Model, Schema, load_docs  # noqa: E402

_BASE: dict | None = None


def base_docs() -> dict:
    """A fresh deep copy of every data file (rules, actions, catalog)."""
    global _BASE
    if _BASE is None:
        _BASE = load_docs(Schema())[0]
    return copy.deepcopy(_BASE)


def entry(docs: dict, cls: str, id_: str) -> dict:
    """The instance « id_ » of a class, wherever it is written (top level or inside another)."""
    def walk(node):
        if isinstance(node, dict):
            if node.get("id") == id_:
                yield node
            for value in node.values():
                yield from walk(value)
        elif isinstance(node, list):
            for value in node:
                yield from walk(value)

    for doc in docs.values():
        for item in doc.get(cls, []):
            if item.get("id") == id_:
                return item
    for doc in docs.values():
        for hit in walk(doc):
            return hit
    raise KeyError(f"{cls}:{id_}")


def validate(docs: dict, **context):
    return Model(docs=docs).validate(**context)
