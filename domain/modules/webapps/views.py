"""The example module's views: texts produced from the catalog for the guides ("domain sync")."""
from ontology import view


@view("apps-table")
def apps_table(ctx):
    """The apps, one row each: what an agent needs to find them."""
    lines = ["| App | Port | Service | Data |", "|---|---|---|---|"]
    for app in sorted(ctx.all("App"), key=lambda a: a.follow("endpoint.port") or 0):
        service = app.follow("service")
        unit = f"`{service.get('unit')}` ({service.get('scope')})" if service else "—"
        data = ", ".join(sorted({ds.get("sensitivity") for ds in app.many("data")})) or "—"
        status = "" if app.get("status") == "active" else f" ({app.get('status')})"
        lines.append(f"| **{app.get('display_name')}**{status} | {app.follow('endpoint.port') or '—'} | {unit} | {data} |")
    return "\n".join(lines)
