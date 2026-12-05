"""The core's views: texts produced from the catalog for the guides ("domain sync")."""
from ontology import module_of, view

ICONS = {"locked": "🔒", "checked": "⚙️", "schema": "📐", "written": "📝"}
MODULE_TITLES = {"core": "Core", "webapps": "Web apps"}


@view("rule-list")
def rule_list(ctx):
    """Every rule, one line each, by module: code, how it holds, label."""
    by_module = {}
    for rule in ctx.all("Rule"):
        by_module.setdefault(module_of(rule), []).append(rule)
    lines = []
    for module in ctx.schema.modules:
        rules = sorted(by_module.get(module, []), key=lambda r: r.get("code", ""))
        if not rules:
            continue
        lines.append(f"**{MODULE_TITLES.get(module, module)}**")
        lines += [f"- {r.get('code')} {ICONS[r.get('enforcement')]} {r.get('label')}" for r in rules]
        lines.append("")
    return "\n".join(lines)
