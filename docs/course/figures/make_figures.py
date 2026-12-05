"""The course's figures, as SVG files next to this script.

Hand-placed diagrams for the ideas; the class tree is drawn from the ontology itself: run again
after you change it.

    .venv/bin/python docs/course/figures/make_figures.py      (from the repository's root)

Every figure is 360 px wide (a phone), carries its own background (legible on a light or a dark
page, in the docs app as on GitHub) and switches to dark colours with the reader's system setting.
"""
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "domain"))

from ontology import Model  # noqa: E402

W = 360
FONT = "Inter, system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"

# Roles: model (teal), read (blue), human (amber), problem (rose), prose (grey).
STYLE = """
.bg{fill:#f7f5f0}.ink{fill:#24211c}.mute{fill:#6b655a}.line{stroke:#8f887a;fill:none}
.card{fill:#fff;stroke:#ddd7ca}.grid{stroke:#e4dfd4}
.f-model{fill:#d6efe9}.s-model{stroke:#2a8c7a}.t-model{fill:#1d6b5d}
.f-read{fill:#dfe8f8}.s-read{stroke:#3d68b8}.t-read{fill:#2c55a0}
.f-human{fill:#f9e9cd}.s-human{stroke:#c07a10}.t-human{fill:#8e5600}
.f-bad{fill:#f8dddd}.s-bad{stroke:#c04848}.t-bad{fill:#a33030}
.f-prose{fill:#ebe8e1}.s-prose{stroke:#9b9486}.t-prose{fill:#5a5449}
.f-dark{fill:#2f2a23}.t-onDark{fill:#f7f2e8}
@media (prefers-color-scheme: dark){
.bg{fill:#221f1a}.ink{fill:#f1ede4}.mute{fill:#b3ab9c}.line{stroke:#8f887a}
.card{fill:#2d2922;stroke:#463f35}.grid{stroke:#3a342c}
.f-model{fill:#1d3a34}.t-model{fill:#8fd8c6}.f-read{fill:#22304b}.t-read{fill:#a7c2f2}
.f-human{fill:#46361a}.t-human{fill:#f2c47e}.f-bad{fill:#472424}.t-bad{fill:#f2a3a3}
.f-prose{fill:#36312a}.t-prose{fill:#cfc7b8}.f-dark{fill:#f1ede4}.t-onDark{fill:#24211c}
}
"""


class Fig:
    def __init__(self, name: str, title: str, height: int):
        self.name, self.title, self.h = name, title, height
        self.parts: list[str] = []

    def add(self, s: str) -> None:
        self.parts.append(s)

    def text(self, x, y, s, size=12, cls="ink", weight=400, anchor="start"):
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" class="{cls}" '
                 f'text-anchor="{anchor}">{escape(s)}</text>')

    def lines(self, x, y, rows, size=11, cls="mute", weight=400, anchor="start", step=None):
        for i, r in enumerate(rows):
            self.text(x, y + i * (step or size + 4), r, size, cls, weight, anchor)

    def box(self, x, y, w, h, role, title, sub=(), center=False, size=13):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" class="f-{role} s-{role}" stroke-width="1.2"/>')
        tx, anchor = (x + w / 2, "middle") if center else (x + 12, "start")
        top = y + (h - (size + (len(sub) * 15))) / 2 + size - 1 if center else y + 20
        self.text(tx, top, title, size, f"t-{role}", 700, anchor)
        self.lines(tx, top + 16, sub, 11, f"t-{role}", 400, anchor, 14)

    def arrow(self, x1, y1, x2, y2, dashed=False, label=None, lx=None, ly=None):
        dash = ' stroke-dasharray="4 3"' if dashed else ""
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" class="line" stroke-width="1.4"{dash} marker-end="url(#a)"/>')
        if label:
            self.text(lx if lx is not None else (x1 + x2) / 2 + 6, ly if ly is not None else (y1 + y2) / 2 + 4, label, 10, "mute")

    def svg(self) -> str:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {self.h}" width="{W}" height="{self.h}" '
                f'font-family="{FONT}" role="img" aria-label="{escape(self.title)}">\n<title>{escape(self.title)}</title>\n'
                f'<style>{STYLE}</style>\n'
                '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                '<path d="M0 0L10 5L0 10z" class="mute"/></marker></defs>\n'
                f'<rect width="{W}" height="{self.h}" rx="14" class="bg"/>\n' + "\n".join(self.parts) + "\n</svg>\n")

    def save(self) -> None:
        (HERE / f"{self.name}.svg").write_text(self.svg(), encoding="utf-8")


# ---------------------------------------------------------------------------------------- figures

def problem() -> Fig:
    f = Fig("problem", "One rule copied into five files, against one rule cited by five files", 352)
    f.text(18, 30, "Before: the rule is copied", 13, "ink", 700)
    f.text(18, 46, "five texts to keep in sync by hand", 11, "mute")
    for i in range(5):
        x = 18 + i * 66
        drift = i == 3
        f.box(x, 58, 58, 74, "bad" if drift else "prose", "R12", ["copy" if not drift else "drifted"], center=True, size=12)
        for k in range(3):
            f.add(f'<rect x="{x + 10}" y="{106 + k * 7}" width="{38 - k * 8}" height="3" rx="1.5" class="f-{"bad" if drift else "prose"}" opacity=".9"/>')
    f.add(f'<line x1="18" y1="158" x2="{W - 18}" y2="158" class="grid"/>')
    f.text(18, 184, "After: the rule lives once", 13, "ink", 700)
    f.text(18, 200, "files cite it by its code; code checks it", 11, "mute")
    for i in range(5):
        x = 18 + i * 66
        f.box(x, 212, 58, 40, "read", "cites", center=True, size=11)
        f.arrow(x + 29, 252, W / 2 + (i - 2) * 16, 290)
    f.box(W / 2 - 90, 292, 180, 46, "model", "R12 in the model", ["statement · checks · sources"], center=True)
    return f


def layers() -> Fig:
    f = Fig("layers", "Architecture: ontology, rules and catalog feed one engine, which projects, enforces and shows", 436)
    f.text(18, 28, "The model (versioned YAML)", 13, "ink", 700)
    f.box(18, 40, W - 36, 50, "model", "Ontology", ["the kinds of things: classes, enums"])
    f.box(18, 98, W - 36, 50, "model", "Rules & actions", ["constraints, checks, who does what"])
    f.box(18, 156, W - 36, 50, "model", "Catalog", ["the real things: apps, ports, secrets…"])
    f.text(W - 30, 60, "schema.yaml", 10, "t-model", 400, "end")
    f.text(W - 30, 118, "rules.yaml · checks.py", 10, "t-model", 400, "end")
    f.text(W - 30, 176, "catalog/*.yaml", 10, "t-model", 400, "end")
    f.arrow(130, 208, 130, 236)
    f.add(f'<rect x="18" y="238" width="216" height="64" rx="10" class="f-dark"/>')
    f.text(30, 262, "domain — the engine", 13, "t-onDark", 700)
    f.text(30, 280, "validate · can · pending", 11, "t-onDark")
    f.text(30, 294, "sync · show · rules · --json", 11, "t-onDark")
    f.box(246, 238, W - 264, 64, "prose", "The server", ["files, services,", "git (live)"], size=12)
    f.arrow(246, 270, 236, 270)
    cols = [("read", "Projects", ["guides", "app.json", "JSON"]),
            ("human", "Enforces", ["hooks, CI", "deploy-app", "root deploy"]),
            ("read", "Shows", ["a dashboard", "docs app", "alerts"])]
    cw = (W - 36 - 16) / 3
    for i, (role, title, items) in enumerate(cols):
        x = 18 + i * (cw + 8)
        f.arrow(126, 304, x + cw / 2, 338)
        f.box(x, 340, cw, 80, role, title, items)
    return f


def ladder(model: Model) -> Fig:
    # The case study's numbers (the course tells its story); `model` is unused on purpose, so the
    # figure does not change with your own catalog.
    before = {"locked": 7, "checked": 12, "schema": 0, "written": 31}   # at the audit
    counts = {"locked": 5, "checked": 40, "schema": 3, "written": 17}   # after phase 3
    rows = [("locked", "Locked", "the OS refuses"), ("checked", "Checked", "code finds it"),
            ("schema", "Schema", "a field's shape"), ("written", "Written", "nobody checks")]
    f = Fig("ladder", "How the rules hold in the case study, at the audit and after phase 3", 300)
    f.text(18, 28, "How the rules hold", 13, "ink", 700)
    f.add('<rect x="18" y="40" width="12" height="8" rx="2" class="f-prose s-prose"/>')
    f.text(34, 48, f"at the audit ({sum(before.values())})", 11, "mute")
    f.add('<rect x="150" y="40" width="12" height="8" rx="2" class="f-model s-model"/>')
    f.text(166, 48, f"now ({sum(counts.values())})", 11, "mute")
    top, scale = 66, (W - 150) / max(max(counts.values()), max(before.values()))
    for i, (key, label, note) in enumerate(rows):
        y = top + i * 56
        f.text(18, y + 14, label, 12, "ink", 700)
        f.text(18, y + 28, note, 10, "mute")
        for j, (value, role) in enumerate(((before[key], "prose"), (counts[key], "model"))):
            by = y + 4 + j * 18
            f.add(f'<rect x="112" y="{by}" width="{max(value * scale, 2):.1f}" height="14" rx="3" class="f-{role} s-{role}" stroke-width="1"/>')
            f.text(118 + value * scale, by + 11, str(value), 11, f"t-{role}", 700)
    f.text(18, 290, "Phases 1–3 moved rules up, from Written to Checked.", 11, "mute")
    return f


def gate() -> Fig:
    f = Fig("gate", "One decision point, several enforcement points", 440)
    f.text(18, 28, "Who asks, before acting", 13, "ink", 700)
    peps = [("Agent hook", ["before a command"]), ("deploy-app", ["the normal deploy"]),
            ("Root deploy", ["frozen script"]), ("CI", ["on every push"])]
    bw = (W - 36 - 8) / 2
    for i, (title, sub) in enumerate(peps):
        x, y = 18 + (i % 2) * (bw + 8), 40 + (i // 2) * 62
        f.box(x, y, bw, 54, "human", title, sub)
    f.arrow(W / 2, 162, W / 2, 196, label="“may I?”", lx=W / 2 + 8, ly=184)
    f.add(f'<rect x="40" y="198" width="{W - 80}" height="62" rx="10" class="f-dark"/>')
    f.text(W / 2, 222, "domain can <action> <entry>", 13, "t-onDark", 700, "middle")
    f.text(W / 2, 240, "the decision point", 11, "t-onDark", 400, "middle")
    f.arrow(W / 2, 288, W / 2, 262, label="facts", lx=W / 2 + 8, ly=280)
    f.box(18, 290, W - 36, 44, "model", "Catalog + rules + live facts", center=True, size=12)
    f.text(18, 366, "The answer, with its reasons", 13, "ink", 700)
    f.box(18, 376, (W - 44) / 2, 48, "model", "✓ Allowed", ["+ written reminders"], size=12)
    f.box(26 + (W - 44) / 2, 376, (W - 44) / 2, 48, "bad", "✗ Refused", ["R06 copy is stale"], size=12)
    return f


def obligation() -> Fig:
    f = Fig("obligation", "From a drifted fact to a human action, told once", 430)
    steps = [("model", "A fact drifts", "the root copy ≠ its source"),
             ("model", "A rule fails", "R06, checked live"),
             ("human", "An action is pending", "who: you · exact command"),
             ("read", "The agent tells you, once", "Stop hook, end of its turn"),
             ("human", "You run it", "in the server's terminal"),
             ("model", "Green again", "nothing pending")]
    f.text(18, 28, "Obligations: when it is your turn", 13, "ink", 700)
    for i, (role, title, sub) in enumerate(steps):
        y = 48 + i * 60
        if i < len(steps) - 1:
            f.add(f'<line x1="36" y1="{y + 18}" x2="36" y2="{y + 60}" class="line" stroke-width="1.4"/>')
        f.add(f'<circle cx="36" cy="{y + 18}" r="14" class="f-{role} s-{role}" stroke-width="1.4"/>')
        f.text(36, y + 22, str(i + 1), 12, f"t-{role}", 700, "middle")
        f.text(62, y + 16, title, 13, "ink", 700)
        f.text(62, y + 32, sub, 11, "mute")
    legend = [("model", "the model"), ("read", "the agent"), ("human", "you")]
    for i, (role, label) in enumerate(legend):
        x = 18 + i * 110
        f.add(f'<circle cx="{x + 6}" cy="414" r="6" class="f-{role} s-{role}"/>')
        f.text(x + 18, 418, label, 11, "mute")
    return f


def lifecycle() -> Fig:
    f = Fig("lifecycle", "An app's life: declared, then created, then retired", 210)
    f.text(18, 28, "Declare first, then create", 13, "ink", 700)
    states = [("model", "planned", ["the entry", "only"]),
              ("read", "active", ["deploys", "pass the", "gate"]),
              ("prose", "retired", ["stopped,", "kept in", "history"])]
    bw = (W - 36 - 2 * 18) / 3
    for i, (role, title, sub) in enumerate(states):
        x = 18 + i * (bw + 18)
        f.box(x, 44, bw, 84, role, title, sub, size=13)
        if i < 2:
            f.arrow(x + bw + 1, 86, x + bw + 17, 86)
    f.lines(18, 156, ["No entry, no repo, no service, no address (R68):", "declare first, then create, as in infrastructure", "as code."], 11)
    return f


def landscape() -> Fig:
    f = Fig("landscape", "Where each way of steering an agent sits: free text to typed facts, advice to enforcement", 420)
    f.text(18, 28, "Steering an agent: two axes", 13, "ink", 700)
    x0, y0, x1, y1 = 40, 50, W - 18, 360
    f.add(f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="8" class="card"/>')
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    f.add(f'<line x1="{mx}" y1="{y0}" x2="{mx}" y2="{y1}" class="grid"/><line x1="{x0}" y1="{my}" x2="{x1}" y2="{my}" class="grid"/>')
    f.text((x0 + x1) / 2, y1 + 20, "advice  →  enforced", 11, "mute", 600, "middle")
    f.add(f'<text x="22" y="{(y0 + y1) / 2}" font-size="11" font-weight="600" class="mute" text-anchor="middle" '
          f'transform="rotate(-90 22 {(y0 + y1) / 2})">free text  →  typed facts</text>')
    pts = [  # (x 0-1 enforced, y 0-1 structured, label, role, align)
        (0.10, 0.10, "CLAUDE.md, AGENTS.md", "prose", "start"),
        (0.16, 0.24, "Skills", "prose", "start"),
        (0.12, 0.38, "RAG", "prose", "start"),
        (0.42, 0.48, "MCP tools", "read", "start"),
        (0.80, 0.14, "Hooks alone", "human", "end"),
        (0.84, 0.56, "OPA, Cedar", "human", "end"),
        (0.30, 0.86, "OWL / RDF", "read", "start"),
        (0.18, 0.70, "Backstage", "read", "start"),
        (0.86, 0.88, "This model", "model", "end"),
    ]
    for px, py, label, role, align in pts:
        cx, cy = x0 + px * (x1 - x0), y1 - py * (y1 - y0)
        big = role == "model"
        f.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{9 if big else 6}" class="f-{role} s-{role}" stroke-width="1.6"/>')
        dx = 12 if align == "start" else -12
        f.text(cx + dx, cy + 4, label, 12 if big else 11, "ink" if big else "mute", 700 if big else 500, align)
    f.lines(18, 398, ["They combine: the model sits under the others."], 11)
    return f


def context() -> Fig:
    f = Fig("context", "What single-sourcing changed in the guides (phase 2)", 300)
    f.text(18, 28, "The guides, before and after", 13, "ink", 700)
    rows = [("Lines of guides", 1094, 680, ""), ("“No private data”, mentions", 15, 5, ""),
            ("Port range written", 9, 1, ""), ("Always-loaded guide, KB", 5.2, 8.3, "grew: the rule index")]
    for i, (label, a, b, note) in enumerate(rows):
        y = 50 + i * 60
        scale = (W - 120) / max(a, b)
        f.text(18, y + 10, label, 12, "ink", 700)
        for j, (value, role) in enumerate(((a, "prose"), (b, "model" if b <= a else "human"))):
            by = y + 18 + j * 16
            f.add(f'<rect x="18" y="{by}" width="{value * scale:.1f}" height="12" rx="3" class="f-{role} s-{role}" stroke-width="1"/>')
            f.text(24 + value * scale, by + 10, f"{value:g}", 11, f"t-{role}", 700)
        if note:
            f.text(W - 18, y + 10, note, 10, "t-human", 500, "end")
    f.text(18, 292, "grey: before · colour: after", 10, "mute")
    return f


def classes(model: Model) -> Fig:
    schema = model.schema
    kids: dict[str | None, list[str]] = {}
    for name, c in schema.classes.items():
        kids.setdefault(c.is_a, []).append(name)
    order: list[tuple[str, int]] = []

    def walk(name, depth):
        order.append((name, depth))
        for k in kids.get(name, []):
            walk(k, depth + 1)

    walk("Thing", 0)
    parts = [n for n in kids.get(None, []) if n != "Thing"]
    h = 90 + len(order) * 22 + 36
    f = Fig("classes", "The ontology's classes (drawn from schema.yaml)", h)
    f.text(18, 28, "The classes, from schema.yaml", 13, "ink", 700)
    f.add('<rect x="18" y="38" width="12" height="10" rx="2" class="f-model s-model"/>')
    f.text(34, 47, "core module", 11, "mute")
    f.add('<rect x="130" y="38" width="12" height="10" rx="2" class="f-read s-read"/>')
    f.text(146, 47, "apps module", 11, "mute")
    seen: dict[int, float] = {}
    for i, (name, depth) in enumerate(order):
        y, x = 70 + i * 22, 22 + depth * 26
        c = schema.classes[name]
        role = "model" if c.module == "core" else "read"
        if depth:
            px = 22 + (depth - 1) * 26 + 8
            f.add(f'<path d="M{px} {seen[depth - 1] + 16} V{y + 6} H{x}" class="line" stroke-width="1"/>')
        seen[depth] = y
        label = name + (" (abstract)" if c.abstract else "")
        width = 16 + len(label) * 8.2
        f.add(f'<rect x="{x}" y="{y - 4}" width="{width:.0f}" height="20" rx="6" class="f-{role} s-{role}" stroke-width="1"/>')
        f.text(x + 7, y + 10, label, 12, f"t-{role}", 600)
    y = 84 + len(order) * 22
    f.text(18, y, "Parts written inside an entry:", 11, "mute", 600)
    f.text(18, y + 16, " · ".join(parts), 11, "mute")
    return f


def main() -> None:
    model = Model()
    for fig in (problem(), layers(), ladder(model), gate(), obligation(), lifecycle(), landscape(), context(), classes(model)):
        fig.save()
        print(f"✏️ {fig.name}.svg")


if __name__ == "__main__":
    main()
