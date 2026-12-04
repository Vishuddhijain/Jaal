"""Scores Part D on data/business_cases.json (written by generate_businesses.py)."""
import json
from pathlib import Path
from engine import World
from business import kundli
R = Path(__file__).parent
cases = json.loads((R / "data" / "business_cases.json").read_text(encoding="utf-8"))
w = World(); ok = 0
for c in cases:
    k = kundli(c["input"], w)
    good = k["verdict"] == c["expected"] and (not c.get("expects_flag") or k.get("flags"))
    ok += bool(good)
    print(f"{'PASS' if good else 'FAIL'}  {c['id']}  score={k['trust_score']}  {k['verdict']}" + ("" if good else f"   (expected {c['expected']})"))
print(f"\nPart D: {ok}/{len(cases)} cases correct")
json.dump({"correct": ok, "total": len(cases)}, open(R / "reports" / "business_score.json", "w"))
