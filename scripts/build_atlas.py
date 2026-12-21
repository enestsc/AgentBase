"""Rebuild docs/skill-atlas.html from the packaged skill catalog. Offline."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERDICTS = {"core": 1, "suggest": 2, "hold": 3}


def build() -> str:
    catalog = json.loads((ROOT / "src/agentbase/assets/skill-catalog.json").read_text(encoding="utf-8"))
    status = json.loads((ROOT / "docs/skill-status.json").read_text(encoding="utf-8"))
    scan = json.loads((ROOT / "docs/skill-scan.json").read_text(encoding="utf-8"))["repos"]
    rows = []
    for item in catalog["items"]:
        story = item["story"]
        state, found = status[item["repo"]], scan.get(item["repo"])
        line = (f"NVIDIA SkillSpector: {found['scanned']} skill klasörü tarandı, {found['flagged']} tanesi yüksek ya da kritik "
                "ham puan aldı (katalog taraması; elle doğrulanmadı)." if found else "Taranacak SKILL.md klasörü yok.")
        if found and state["state"] == "installed":
            line += " Kurulan skill'ler ayrıca elle incelendi (docs/skill-review.md)."
        if found and found["failed"]:
            line += f" {found['failed']} klasörde tarama tamamlanamadı."
        rows.append({"repo": item["repo"], "cat": item["category"], "what": item["what"], "note": item["note"],
                     "compat": item["compat"], "cost": item["cost"], "stars": item["stars"], "pushed": item["pushed"],
                     "arch": item["archived"], "lic": item["license"] or "yok", "verdict": VERDICTS[item["verdict"]],
                     "kind": story["kind"], "prompt": story["prompt"], "before": story["before"],
                     "after": story["after"], "change": story["change"], "x": story["extra"], "state": state["state"], "why": state["why"], "scan": line})
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    template = (ROOT / "scripts/atlas_template.html").read_text(encoding="utf-8")
    return template.replace("__CHECKED__", catalog["checked"]).replace("__DATA__", data)


if __name__ == "__main__":
    (ROOT / "docs/skill-atlas.html").write_text(build(), encoding="utf-8")
