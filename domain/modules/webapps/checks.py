"""The example module's checks, and its one inference."""
from collections import defaultdict

from ontology import check, derive


def _served(ctx):
    return [a for a in ctx.all("App") if a.follow("service")]


@derive
def service_reads_its_data(ctx):
    """The account that runs an app's service can read that app's data: it joins the readers.
    With the core's R02, an app with private data run by the agent's account is then caught."""
    for app in _served(ctx):
        account = app.follow("service.runs_as")
        for ds in app.many("data"):
            ds.derived.setdefault("readable_by", set()).add(account.id)


@check("user-app-port-range")
def user_app_port_range(ctx):
    for app in ctx.all("App"):
        port = app.follow("endpoint.port")
        if app.get("hosting") == "user_service" and port is not None and not 8100 <= port <= 8199:
            yield app.ref, f"port {port} outside 8100-8199"


@check("ports-unique")
def ports_unique(ctx):
    users = defaultdict(list)
    for app in _served(ctx):
        if (port := app.follow("endpoint.port")) is not None:
            users[port].append(app.ref)
    for port, refs in users.items():
        for ref in refs[1:]:
            yield ref, f"port {port} already taken by {refs[0]}"


@check("private-data-own-account")
def private_data_own_account(ctx):
    agents = ctx.agent_accounts()
    for app in ctx.all("App"):
        if not any(ds.get("sensitivity") == "private" for ds in app.many("data")):
            continue
        account = app.follow("service.runs_as")
        if app.get("hosting") != "system_service":
            yield app.ref, "private data, but not a system service"
        elif account is not None and account.id in agents:
            yield app.ref, f"private data, but it runs as {account.id}, an agent account"


@check("hosting-consistent")
def hosting_consistent(ctx):
    for app in ctx.all("App"):
        hosting, service, endpoint = app.get("hosting"), app.follow("service"), app.follow("endpoint")
        if hosting == "none" and (service or endpoint):
            yield app.ref, "hosting none, but a service or an endpoint is declared"
        if hosting in ("user_service", "system_service") and app.get("status") != "planned":
            if not service or not endpoint:
                yield app.ref, f"hosting {hosting} without a service or an endpoint"
            elif service.get("scope") != hosting.split("_")[0]:
                yield app.ref, f"hosting {hosting}, but a {service.get('scope')} service"


@check("service-running", level="live")
def service_running(ctx):
    for app in _served(ctx):
        if app.get("status") != "active":
            continue
        unit, scope = app.follow("service.unit"), app.follow("service.scope")
        cmd = ["systemctl", "--user", "is-active", unit] if scope == "user" else ["systemctl", "is-active", unit]
        _code, out = ctx.run(cmd)
        if out.strip() != "active":
            yield app.ref, f"service {unit}: {out.strip() or 'unknown'}"
