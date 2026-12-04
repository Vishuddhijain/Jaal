"""Offline scorer. The ONLY file that reads the ground-truth file (data/answer_key.json).

Reports three things separately so a good score cannot hide a weakness:
  1. Campaign recovery: B-cubed over indicators that truly belong to a campaign.
  2. Decoy handling: how many benign / shared-tooling indicators were wrongly attributed.
  3. Seed sweep: pivot precision, recall and latency for every domain and strong indicator used as a seed.
"""
import json, time
from collections import Counter, defaultdict
from pathlib import Path
from engine import World, recover_campaigns, pivot, LINK_T

ROOT = Path(__file__).parent


def bcubed(truth, pred, ids):
    tc, pc = defaultdict(set), defaultdict(set)
    for i in ids:
        tc[truth[i]].add(i); pc[pred[i]].add(i)
    ps = sum(len(tc[truth[i]] & pc[pred[i]]) / len(pc[pred[i]]) for i in ids) / len(ids)
    rs = sum(len(tc[truth[i]] & pc[pred[i]]) / len(tc[truth[i]]) for i in ids) / len(ids)
    return ps, rs, 2 * ps * rs / (ps + rs)


def r3(t):
    return {"precision": round(t[0], 4), "recall": round(t[1], 4), "f1": round(t[2], 4)}


def main():
    w = World(); pred = recover_campaigns(w)
    truth = json.loads((ROOT / "data" / "answer_key.json").read_text(encoding="utf-8"))
    ids = list(truth)
    scam = [i for i in ids if truth[i] != "NONE"]
    benign = [i for i in ids if truth[i] == "NONE"]
    dom = lambda L: [i for i in L if w.by_id[i]["type"] == "domain"]

    allb, scamb, domb = bcubed(truth, pred, ids), bcubed(truth, pred, scam), bcubed(truth, pred, dom(scam))
    print(f"1. CAMPAIGN RECOVERY (only the {len(scam)} indicators that belong to a planted campaign)")
    print(f"   all types : P {scamb[0]:.3f}  R {scamb[1]:.3f}  F1 {scamb[2]:.3f}")
    print(f"   domains   : P {domb[0]:.3f}  R {domb[1]:.3f}  F1 {domb[2]:.3f}")
    detail = {}
    for c in sorted({truth[i] for i in scam}):
        mem = dom([i for i in scam if truth[i] == c]); cnt = Counter(pred[i] for i in mem)
        detail[c] = {"domains": len(mem), "split": dict(cnt)}
        print(f"   {c:15s} {len(mem):3d} domains -> {dict(cnt)}")
    bd = dom(benign)
    fp = sum(pred[i] != "unattributed" for i in benign); fpd = sum(pred[i] != "unattributed" for i in bd)
    print(f"\n2. DECOY HANDLING ({len(benign)} benign or shared-tooling indicators, {len(bd)} legitimate domains)")
    print(f"   wrongly attributed to a campaign: {fp} indicators ({fpd} domains)")
    kits = [i for i in benign if w.by_id[i]["type"] == "kit"]
    print(f"   resold kit kept out of every campaign: {all(pred[i] == 'unattributed' for i in kits)}")
    print(f"\n   All {len(ids)} mixed together (for the record): P {allb[0]:.3f}  R {allb[1]:.3f}  F1 {allb[2]:.3f}")

    # 3. seed sweep
    seeds = [i for i in w.domains] + [a for a in w.attr_doms if w.conf[a] >= LINK_T]
    ps, rs, lat, leaks, n = [], [], [], 0, 0
    cal = defaultdict(list)    # confidence bin -> [(confidence, was the domain truly in the seed's campaign)]
    members = defaultdict(set)
    for d in dom(scam):
        members[truth[d]].add(d)
    for sd in seeds:
        t = time.perf_counter(); res = pivot(w, w.by_id[sd]["value"]); lat.append(time.perf_counter() - t)
        got = {c["id"] for c in res["connected"]}
        for c in res["connected"]:
            if c["id"] != sd:
                cal[min(int(c["confidence"] * 10) / 10, 0.9)].append((c["confidence"], truth[sd] != "NONE" and truth[c["id"]] == truth[sd]))
        if truth[sd] == "NONE":
            if w.by_id[sd]["type"] == "domain":
                leaks += len(got - {sd}); n += 1
            continue
        camp = members[truth[sd]]
        if not got:
            continue
        ps.append(len(got & camp) / len(got)); rs.append(len(got & camp) / len(camp))
    sweep = {"seeds": len(seeds), "scam_seeds_with_results": len(ps), "mean_precision": round(sum(ps) / len(ps), 4), "mean_recall": round(sum(rs) / len(rs), 4),
             "benign_domain_seeds": n, "benign_seed_leaks": leaks, "mean_ms": round(1000 * sum(lat) / len(lat), 2), "max_ms": round(1000 * max(lat), 2)}
    print(f"\n3. SEED SWEEP ({sweep['seeds']} seeds: every domain plus every strong UPI, phone, cert, telegram, kit)")
    print(f"   scam seeds: pivot precision {sweep['mean_precision']:.3f}, recall {sweep['mean_recall']:.3f}")
    print(f"   benign domain seeds: {n}, scam domains pulled in: {leaks}")
    print(f"   latency: mean {sweep['mean_ms']} ms, max {sweep['max_ms']} ms")
    print("\n4. CONFIDENCE CALIBRATION (every domain returned by every seed: is a stated confidence borne out?)")
    print("   bin        links   mean conf   actually same campaign")
    calib, ece, tot = [], 0.0, sum(len(v) for v in cal.values())
    for b in sorted(cal):
        v = cal[b]; mc = sum(c for c, _ in v) / len(v); pr = sum(ok for _, ok in v) / len(v); ece += len(v) / tot * abs(mc - pr)
        calib.append({"bin": f"{b:.1f}-{b + .1:.1f}", "links": len(v), "mean_confidence": round(mc, 3), "observed_precision": round(pr, 3)})
        print(f"   {b:.1f}-{b + .1:.1f}   {len(v):6d}   {mc:9.2f}   {pr:9.3f}")
    print(f"   expected calibration error {ece:.3f} (confidence is a ranking score, not a probability: in this world every bin is at least as precise as it claims, so it is conservative but does not separate good links from weak ones)")
    out = {"calibration": {"bins": calib, "ece": round(ece, 3)}, "campaign_recovery_all_types": r3(scamb), "campaign_recovery_domains": r3(domb), "mixed_all_indicators": r3(allb), "per_campaign": detail,
           "benign_total": len(benign), "benign_wrongly_attributed": fp, "legit_domains_total": len(bd), "legit_domains_wrongly_attributed": fpd,
           "seed_sweep": sweep, "indicators": len(ids)}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "b3_score.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
