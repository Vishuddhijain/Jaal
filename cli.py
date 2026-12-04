"""python cli.py pivot <seed> | case <seed> | campaigns   [--world my_world.json]   [--explain]"""
import sys, json
from pathlib import Path
from engine import World, pivot, campaigns
from casefile import write_case

def main(a):
    explain = "--explain" in a
    a = [x for x in a if x != "--explain"]
    path = None
    if "--world" in a:
        i = a.index("--world")
        path = a[i + 1] if i + 1 < len(a) else None
        a = a[:i] + a[i + 2:]
        if not path:
            print("--world needs a file path"); return
    if len(a) < 1:
        print(__doc__); return
    try:
        w = World(raw=json.loads(Path(path).read_text(encoding="utf-8"))) if path else World()
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print("Could not load the world file:", e); return
    if a[0] == "pivot":
        p = pivot(w, a[1])
        if not p["found"]:
            print(p["message"]); return
        print(f"Seed {p['seed_value']} ({p['seed_type']}): {len(p['connected'])} domains, {len(p['indicators'])} indicators, {len(p['context'])} weak clues, {len(p['possible'])} possible")
        for c in p["connected"][:15]:
            print(f"  {c['confidence']:.2f} {c['strength']:8s} hops={c['hops']}  {c['value']}")
        if explain:
            print("\nHow this seed was handled:")
            for i, line in enumerate(p.get("explanation", []), 1):
                print(f"  {i}. {line}")
            for c in p["connected"][:5]:
                print(f"\n  Why {c['value']} ({c['confidence']:.2f}):")
                if not c["path"]:
                    print("    " + c["reason"])
                for k, st in enumerate(c["path"], 1):
                    print(f"    step {k}: {st['from']} -> {st['to']} (pair score {st['score']}): " + "; ".join(v["reason"] for v in st["via"] if v["confidence"] >= .5))
    elif a[0] == "case":
        case, j, pdf = write_case(a[1], w=w)
        print(case.get("summary", case.get("message"))); print(j, pdf)
    elif a[0] == "campaigns":
        for k, v in campaigns(w).items():
            print(k, v["profile"]["likely_theme"], v["profile"]["domains"], "domains")
main(sys.argv[1:])
