"""Build a self-contained synthetic Office for rehearsing an AgentBase product tour."""

import json
import re

from agentbase.catalog import asset, roles

NOW = 1797750000


def demo_state():
    agents = []
    for i, (project, provider, session, role, action, tokens) in enumerate([
        ("Mağaza", "codex", "Ödeme akışı", "Orchestrator", "coordinate", 14860),
        ("Mağaza", "codex", "Ödeme akışı", "debugger", "read", 7400),
        ("Mağaza", "codex", "Ödeme akışı", "qa-test-engineer", "terminal", 4320),
        ("Mağaza", "claude", "Sepet tasarımı", "Orchestrator", "edit", 9260),
        ("Atlas", "claude", "Harita katmanları", "Orchestrator", "browser", 6850),
        ("Pusula", "codex", "Arama dizini", "Orchestrator", "search", 3120),
    ]):
        at = NOW - 4 * i
        agents.append({"id": f"demo-{i}", "projectId": project, "projectName": project, "provider": provider,
                       "source": "recent", "group": session, "sessionName": session, "role": role,
                       "primary": role == "Orchestrator", "activity": action, "activityAt": at,
                       "at": at, "last": at, "state": "working", "stale": False, "usage": {"totalTokens": tokens}})
    agents[2]["skills"] = [
        {"name": "agentbase-test-driven-development", "source": "loaded", "at": NOW - 12},
        {"name": "agentbase-verify-change", "source": "invoked", "at": NOW - 38},
    ]
    agents[1]["skills"] = [{"name": "agentbase-systematic-debugging", "source": "loaded", "at": NOW - 14}]
    quotas = [{"provider": name, "state": "ok", "at": NOW, "windows": {
        "five_hour": {"remaining": short, "reset": NOW + delay},
        "seven_day": {"remaining": week, "reset": NOW + delay + 250000},
    }} for name, short, week, delay in [("codex", 72, 63, 7200), ("claude", 46, 81, 10400)]]
    return {"project": "ÖRNEK VERİ", "at": NOW, "agents": agents, "quota": quotas,
            "hub": {p: {"ready": True} for p in ("codex", "claude")}, "events": [], "edits": [], "claims": [],
            "roles": [{k: r[k] for k in ("id", "title", "access", "skills")} for r in roles()]}


def build():
    html = re.sub(r'<(?:script|link) [^>]*>(?:</script>)?', "", asset("office.html"))
    html = html.replace("</head>", """<meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'">
        <style>""" + asset("office.css") + "</style></head>")
    state = json.dumps(demo_state()).replace("<", r"\u003c")
    mock = f"""
    const sample = {state};
    const localStorage = {{getItem:()=>null, setItem:()=>{{}}}};
    const fetch = async url => {{
      if (url !== "/state") throw Error();
      return {{ok:true,json:async()=>sample}};
    }};
    """
    scripts = [mock, asset("office-model.js"), asset("office.js"), asset("office-insights.js"),
               """setTimeout(()=>{$("connection").textContent="Örnek veri"},0);"""]
    return html.replace("</body>", "".join(f"<script>{code}</script>" for code in scripts) + "</body>")


if __name__ == "__main__":
    print(build())
