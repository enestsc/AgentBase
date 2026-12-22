"""Small bilingual routing table. No file contents or task text leave the machine."""
import re
import unicodedata

from .catalog import external, roles
from .compatibility import delegation
from .config import load_config
from .fs import AgentBaseError, confined
from .skill_updates import PACKS, inventory

# Match an explicit goal first, then use stack hints to break ties.
ROUTES = (
    ("security", r"security|guvenlik|auth\b|authorization|authentication|permission|yetki|privacy|gizlilik|credential|erisim",
     "security-reviewer security-test-engineer security-verifier", "agentbase-security-audit agentbase-security-regression agentbase-verify-security"),
    ("review-feedback", "review feedback|inceleme geri bildirimi", "code-reviewer", "receiving-code-review"),
    ("review", "code review|kod incele|kod gozden", "code-reviewer", "requesting-code-review"),
    ("layout", "layout shift|duzen kayma|yerlesim kayma", "frontend-engineer", "fix-layout-shift"),
    ("interrupt", "interrupt|kesilebilir|iptal edilebilir", "frontend-engineer", "interrupt-ui"),
    ("video", "video|remotion|animation style|animasyon stil|reels|shorts", "frontend-engineer", "agentbase-skill-scout"),
    ("slides", "slayt|sunum|slide|presentation|pitch deck|powerpoint|pptx", "documentation-engineer", "agentbase-skill-scout"),
    ("seo", "seo|aeo|arama gorunurlugu|search visibility|answer engine|app store listing",
     "frontend-engineer documentation-engineer", "agentbase-search-visibility"),
    ("marketing", "marketing|pazarlama|conversion rate|donusum orani|icerik|content|blog|copywriting|social media|"
     "sosyal medya|instagram|linkedin|reklam|kampanya|newsletter|bulten",
     "documentation-engineer", "agentbase-skill-scout"),
    ("research", "research|arastir|arastirma|rakip|competitor|pazar analizi|son 30 gun", "codebase-explorer", "agentbase-skill-scout"),
    ("browser", "browser|tarayici|playwright|e2e", "qa-test-engineer", "agentbase-visual-review agentbase-skill-scout"),
    ("automation", "automation|otomasyon|n8n", "devops-engineer", "agentbase-skill-scout"),
    ("context", "token|context window|baglam penceresi", "task-planner", "agentbase-skill-scout"),
    ("explain", "diagram|diyagram|codebase|kod tabani", "codebase-explorer", "agentbase-explain-project agentbase-skill-scout"),
    ("image", "gorsel uret|image generat|illustrasyon|illustration",
     "documentation-engineer", "agentbase-skill-scout"),
    ("motion", "animation|transition|animasyon|hareket|titreme|layout shift|3d|3 boyutlu|three ?js",
     "frontend-engineer design-reviewer", "agentbase-interaction-design animate review-animations animation-performance"),
    ("design", r"interface|frontend|ui\b|ux\b|design|tasarim|arayuz|responsive|ekran|css|gorsel",
     "frontend-engineer design-reviewer", "agentbase-frontend-design ui-ux-pro-max hallmark emil-design-eng agentbase-visual-review"),
    ("fix", "fix|bug|debug|hata|duzelt|bozul|crash|regres",
     "debugger qa-test-engineer", "agentbase-systematic-debugging agentbase-test-driven-development"),
    ("data", "database|migration|veritabani|sql|sorgu", "database-engineer", "agentbase-verify-change"),
    ("deploy", r"deploy|ci\b|surum|release|dagitim", "devops-engineer", "agentbase-prepare-release"),
    ("backend", "backend|server|sunucu|api", "backend-engineer", "agentbase-test-driven-development"),
    ("docs", "docs|belge|readme|kilavuz|dokuman|documentation", "documentation-engineer", "agentbase-explain-project"),
    ("brainstorm", "brainstorm|beyin firtinasi|fikir", "task-planner", "brainstorming"),
    ("skill", "writing skills|beceri yaz|skill yaz", "documentation-engineer", "writing-skills"),
    ("simplify", "simplify|refactor|sadelestir", "code-reviewer", "karpathy-guidelines"),
    ("execution", "execute plan|plani uygula", "task-planner", "executing-plans"),
    ("parallel", "parallel|paralel", "task-planner", "dispatching-parallel-agents subagent-driven-development"),
    ("worktree", "worktree", "devops-engineer", "using-git-worktrees"),
    ("finish", "finish branch|dali tamamla", "integration-engineer", "finishing-a-development-branch"),
    ("plan", "plan|mimari|architecture|roadmap", "task-planner architect", "agentbase-plan-tasks writing-plans"),
    ("test", "test|coverage|dogrula", "qa-test-engineer", "agentbase-test-driven-development"),
)
STACKS = {"Web": ("package.json", "index.html", "vite.config.ts", "next.config.js"),
          "Python": ("pyproject.toml", "requirements.txt"), ".NET": ("global.json", "Directory.Build.props"),
          "Rust": ("Cargo.toml",), "Go": ("go.mod",)}


def _ready(repo, home, provider):
    """Skill names from a pinned optional pack that are already on disk for this host."""
    base = confined(home, ".claude/skills" if provider == "claude" else ".agents/skills")
    return sorted(name for source, _, names in PACKS.values() if source == repo
                  for name in names if (base / name / "SKILL.md").is_file())


def _external(route_ids, home, provider, restricted):
    catalog = external()
    order = {"core": 0, "suggest": 1, "hold": 2}
    rows = [item for item in catalog["items"]
            if set(item["routes"]) & set(route_ids) and item["compat"] in (provider, "both", "tool")
            and not item["archived"] and not (restricted and item["category"] == "Ajan orkestrasyonu")]
    # The first matched topic is the main one. A later word such as "plan" must not outrank it.
    rows.sort(key=lambda item: (min(route_ids.index(r) for r in set(item["routes"]) & set(route_ids)),
                                order[item["verdict"]], -item["stars"], item["repo"]))
    keys = ("repo", "verdict", "what", "license", "cost", "note", "revision")
    return [{key: item[key] for key in keys}
            | {"checked": catalog["checked"], "ready": _ready(item["repo"], home, provider)} for item in rows[:5]]


def recommend(root, home, goal, provider):
    if not goal.strip() or len(goal) > 2000:
        raise AgentBaseError("Use a short, non-sensitive goal.")
    words = unicodedata.normalize("NFKD", goal.casefold().replace("ı", "i"))
    words = "".join(c for c in words if not unicodedata.combining(c))
    stacks = [name for name, markers in STACKS.items() if any(confined(root, f).is_file() for f in markers)]
    matched = [r for r in ROUTES if re.search(r"\b(?:" + r[1] + r")(?:\b|[aeiu]\b|[a-z]{2,})", words)]
    if not matched and stacks:
        matched = [next(r for r in ROUTES if r[0] == ("design" if "Web" in stacks else "backend"))]
    if not matched:
        matched = [("general", "", "codebase-explorer", "agentbase-explain-project")]
    mode = delegation(root)
    config = load_config(root) if confined(root, ".agentbase/config.json").is_file() else {}
    available = inventory(home)["providers"][provider]
    candidates = list(dict.fromkeys(n for r in matched[:3] for n in r[2].split()))
    specialists = [n for n in candidates if "agentbase-" + n not in available["issues"]]
    skills = list(dict.fromkeys(n for r in matched[:3] for n in r[3].split()))
    skills = [n for n in skills if n not in available["issues"]
              and (n.startswith("agentbase-") or available["auto"] == "active")]
    if provider not in config.get("providers", [provider]) or mode == "restricted" or available["auto"] == "blocked":
        specialists = []
        skills = [n for n in skills if n not in ("dispatching-parallel-agents", "subagent-driven-development")]
    known = {r["id"] for r in roles()}
    configured = provider in config.get("providers", [provider])
    return {"provider": provider, "stack": stacks, "routes": [r[0] for r in matched[:3]],
            "skills": skills, "specialists": ["agentbase-" + n for n in specialists if n in known],
            "execution": config.get("execution"), "delegation": mode, "started": False,
            "external": _external([r[0] for r in matched[:3]], home, provider, mode == "restricted") if configured else [],
            "installed": False,
            "advisory": "Use only where project rules, claims and host permissions allow."}
