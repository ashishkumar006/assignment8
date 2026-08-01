import json, sys
from pathlib import Path

base = Path(sys.argv[1])
rows = []
for sid in sorted(base.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
    if not sid.is_dir() or sid.name.startswith("."):
        continue
    qp = sid / "query.txt"
    q = qp.read_text(encoding="utf-8", errors="replace").strip() if qp.exists() else ""
    if not q:
        continue
    q = q.replace("\n", " ")
    if len(q) > 180:
        q = q[:177] + "..."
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
            out = (j.get("result") or {}).get("output") or {}
            note = ""
            if skill == "critic":
                note = out.get("verdict", "")
            elif skill == "formatter":
                note = (out.get("final_answer") or "")[:120].replace("\n", " | ")
            nodes[j.get("node_id", f.stem)] = (skill, status, note)

    def idx(s):
        try:
            return int(s.split(":")[1])
        except Exception:
            return 0

    ordered = " ".join([f"{s}({st})" for _, (s, st, _) in sorted(nodes.items(), key=lambda kv: idx(kv[0]))])
    critic = next((v for _, (s, _, v) in sorted(nodes.items(), key=lambda kv: idx(kv[0])) if s == "critic"), "")
    rows.append((sid.name, q, ordered, critic))

for sid, q, seq, critic in rows:
    print(f"{sid}\t{q}\t{seq}\tcritic={critic}")
