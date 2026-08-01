import json, sys
from pathlib import Path

base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("state/sessions")
for sid in sorted(base.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
    if not sid.is_dir() or sid.name.startswith("."):
        continue
    qp = sid / "query"
    q = qp.read_text(encoding="utf-8", errors="replace").strip() if qp.exists() else ""
    nodes = {}
    ndir = sid / "nodes"
    if ndir.exists():
        for f in sorted(ndir.glob("n_*.json")):
            try:
                j = json.loads(f.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                continue
            skill = j.get("skill", "?")
            status = j.get("status", "?")
            verdict = ""
            if skill == "critic":
                verdict = (j.get("result", {}).get("output") or {}).get("verdict", "")
            if skill == "formatter":
                verdict = ((j.get("result", {}).get("output") or {}).get("final_answer") or "")[:100].replace("\n", " | ")
            nodes[j.get("node_id", f.stem)] = (skill, status, verdict)

    def idx(s):
        try:
            return int(s.split(":")[1])
        except Exception:
            return 0

    ordered = sorted(nodes.items(), key=lambda kv: idx(kv[0]))
    seq = " ".join([f"{s}({st})" for _, (s, st, _) in ordered])
    critic = next((v for s, st, v in ordered if s == "critic"), "")
    print(f"{sid.name}\t{q}\t{seq}\tcritic={critic}")
