"""Held-out generalisation test: regenerate the world with other random seeds (the engine was tuned on seed 7)
and score the SAME engine, unchanged.   python heldout.py [seed ...]
Reads the answer key (like evaluate.py); the engine does not."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
from engine import World, recover_campaigns
from evaluate import bcubed
ROOT = Path(__file__).parent
seeds = [int(x) for x in sys.argv[1:]] or [11, 23, 42, 101, 2026]
print(f"{'seed':>6} {'inds':>5} {'P':>6} {'R':>6} {'F1':>6}  benign wrongly attributed")
for s in seeds:
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([sys.executable, "generate_world.py"], cwd=ROOT, env={**os.environ, "JAAL_SEED": str(s), "JAAL_OUT": d},
                       check=True, stdout=subprocess.DEVNULL)
        w = World(Path(d) / "world.json"); pred = recover_campaigns(w)
        truth = json.loads((Path(d) / "answer_key.json").read_text(encoding="utf-8"))
    scam = [i for i in truth if truth[i] != "NONE"]; ben = [i for i in truth if truth[i] == "NONE"]
    p, r, f = bcubed(truth, pred, scam)
    fp = sum(pred[i] != "unattributed" for i in ben)
    print(f"{s:>6} {len(truth):>5} {p:6.3f} {r:6.3f} {f:6.3f}  {fp}/{len(ben)}")
