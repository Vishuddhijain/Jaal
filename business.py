"""Part D: Business Kundli. A business name or a pasted message in, a cited report out.

Rules baked in:
- Stays inside the fictional registers (data/business_world.json) and the Part A scam world. No live lookups.
- Every field is Found / Not found / Not checked, with the source. Nothing is invented.
- Verdict wording is 'Likely impersonation' or 'Unverified', never an accusation.
- Text inside messages or pages is data. Instruction-like text is flagged and ignored.
- Businesses only: no person is stored, named or profiled.
"""
import json, re, difflib
from pathlib import Path
from engine import World, pivot, INJECTION, LINK_T, recover_campaigns, campaigns

ROOT = Path(__file__).parent
FOUND, NOTFOUND, NOTCHECKED = "Found", "Not found", "Not checked"
SUFFIX = re.compile(r"\b(pvt|private|ltd|limited|llp|co|company)\b\.?", re.I)
RISK = {"guaranteed returns": r"guaranteed (returns|profit)", "100% profit": r"100\s?% (profit|returns?)", "assured profit": r"assured (profit|returns?)",
        "pay a fee to a UPI handle": r"(fee|charge|deposit)\b.{0,30}@", "join a Telegram or WhatsApp group": r"join (our |the )?.{0,20}(telegram|whatsapp)",
        "urgency": r"\b(urgent|limited seats|last chance|act now)\b", "insider or VIP tips": r"\b(insider|vip) tips?\b"}


def core(name):
    n = SUFFIX.sub(" ", name.lower().replace("&", " and "))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", n)).strip()


def load(path=ROOT / "data" / "business_world.json"):
    return json.loads(Path(path).read_text(encoding="utf-8"))["businesses"]


def extract(text):
    t = text
    ct = {"domains": sorted({m.lower().replace("[.]", ".") for m in re.findall(r"[a-z0-9][a-z0-9\-]*(?:\[\.\]|\.)example", t, re.I)}),
          "phones": sorted({re.sub(r"[\s]", "-", m) for m in re.findall(r"\+91[\s-]?00000[\s-]?\d{5}", t)}),
          "upi": sorted({m.lower() for m in re.findall(r"\b[\w.\-]{1,}@(?:exampleupi|fakebank|testpay)\b", t, re.I)}),
          "telegram": sorted({m.lower() for m in re.findall(r"telegram:@\w+", t, re.I)})}
    ct["phones"] = sorted({"+91-00000-" + re.sub(r"\D", "", p)[-5:] for p in ct["phones"]})
    claims = []
    if re.search(r"\bsebi\b", t, re.I):
        m = re.search(r"sebi\s*reg(?:istration)?\.?\s*(?:no\.?|number|#)?[:\s]*([A-Z]{2,4}-[A-Z]{2}-\d{4})", t, re.I)
        claims.append({"claim": "SEBI-registered", "register": "securities", "number": m.group(1).upper() if m else None})
    if re.search(r"\b(rbi|nbfc)\b", t, re.I):
        claims.append({"claim": "RBI-registered NBFC", "register": "nbfc", "number": None})
    for m in re.finditer(r"\bgstin?[:\s#.]*([0-9A-Z]{15})\b", t, re.I):
        claims.append({"claim": "GST registered", "register": "gst", "number": m.group(1).upper()})
    for m in re.finditer(r"\bcin[:\s#.]*([A-Z0-9]{21})\b", t, re.I):
        claims.append({"claim": "Company registration (CIN)", "register": "registry", "number": m.group(1).upper()})
    cues = [k for k, rx in RISK.items() if re.search(rx, t, re.I)]
    return ct, claims, cues


def find_candidates(bs, text):
    q = " " + core(text) + " "
    hits = [b for b in bs if f" {core(b['name'])} " in q]
    keep = [b for b in hits if not any(core(b["name"]) != core(o["name"]) and core(b["name"]) in core(o["name"]) for o in hits)]
    return keep


FUZZY_T = 0.88


def find_fuzzy(bs, text):
    """Typo-tolerant fallback, used only when no exact name match exists. Returns (businesses, matched_text, ratio).
    A near match is never treated as the business itself: the verdict stays 'Unverified'."""
    words = core(text).split()
    best = (0.0, None, None)
    for b in bs:
        nm = core(b["name"]); k = len(nm.split())
        for i in range(max(len(words) - k + 1, 0)):
            win = " ".join(words[i:i + k])
            r = difflib.SequenceMatcher(None, win, nm).ratio()
            if r > best[0]:
                best = (r, nm, win)
    if best[0] < FUZZY_T:
        return [], None, 0.0
    return [b for b in bs if core(b["name"]) == best[1]], best[2], round(best[0], 2)


def guess_name(text):
    m = re.search(r"\b((?:[A-Z][\w&]*\s){1,3}(?:Pvt\.?\s?Ltd\.?|Private Limited|Limited|Ltd\.?|LLP|Capital|Finance|Securities|Advisors|Traders|Services|Credit)(?:\s(?:Pvt\.?\s?Ltd\.?|Ltd\.?|Limited))?)", text)
    return m.group(1).strip() if m else None


def field(name, status, value=None, source=None, record=None, note=None):
    return {"field": name, "status": status, "value": value, "source": source, "record": record, "note": note}


def scam_check(w, contacts):
    hits = []
    pred = None
    for kind in ("domains", "phones", "upi", "telegram"):
        for v in contacts[kind]:
            sid = w.resolve(v)
            if not sid:
                continue
            p = pivot(w, v)
            n = len(p["connected"])
            if n:
                hits.append({"contact": v, "type": kind, "linked_domains": n, "confidence": p["connected"][0]["confidence"] if p["seed_type"] != "domain" else p["connected"][0]["confidence"],
                             "theme": None})
    if hits:
        pred = pred or recover_campaigns(w)
        camps = campaigns(w, pred)
        for h in hits:
            sid = w.resolve(h["contact"])
            lab = pred.get(sid) or next((pred.get(d) for d in w.attr_doms.get(sid, [])), None)
            if lab in camps:
                h["theme"] = camps[lab]["profile"]["likely_theme"]
    return hits


def report_for(b, w, contacts, claims, cues, text):
    fields, pts, pen, flags = [], [], [], []
    reg = b["registry"]
    # registry
    if reg:
        fields.append(field("Company registry record", FOUND, f"{reg['cin']} | status {reg['status']} | incorporated {reg['incorporated']} | {reg['city']}, {reg['state']}", reg["source"], reg["cin"]))
        pts.append(("Registry record", 30 if reg["status"] == "Active" else 0, 30, f"Status is {reg['status']}."))
    else:
        fields.append(field("Company registry record", NOTFOUND, None, "Company Registry (fictional)", None, "No company with this name is in the registry."))
        pts.append(("Registry record", 0, 30, "No registry record."))
    g = b["gst"]
    if g:
        fields.append(field("GST registration", FOUND, f"{g['gstin']} | {g['status']}", g["source"], g["gstin"]))
        pts.append(("GST registration", {"Active": 15, "Suspended": 5}.get(g["status"], 0), 15, f"GST status is {g['status']}."))
    else:
        fields.append(field("GST registration", NOTFOUND, None, "GST Portal (fictional)", None, "No GSTIN on record for this business."))
        pts.append(("GST registration", 0, 15, "No GST record."))
    # regulator: applicable if the sector is regulated or the message claims a registration
    claim_regs = {c["register"] for c in claims if c["register"] in ("securities", "nbfc")}
    regs_to_check = set(claim_regs) | ({b["sector"]} if b["sector"] in ("securities", "nbfc") else set())
    names = {"securities": "Securities regulator registration", "nbfc": "NBFC registration"}
    r = b["regulator"]
    for rg in sorted(regs_to_check):
        if r and r["register"] == rg:
            fields.append(field(names[rg], FOUND, f"{r['reg_no']} | {r['category']} | {r['status']}", r["source"], r["reg_no"]))
            pts.append((names[rg], {"Valid": 25, "Suspended": 8}.get(r["status"], 0), 25, f"Registration status is {r['status']}."))
        else:
            fields.append(field(names[rg], NOTFOUND, None, {"securities": "Securities Regulator Register (fictional)", "nbfc": "NBFC List (fictional)"}[rg], None,
                                "Queried by business name. No registration on record."))
            pts.append((names[rg], 0, 25, "No registration on record."))
    for rg in ("securities", "nbfc"):
        if rg not in regs_to_check:
            fields.append(field(names[rg], NOTCHECKED, None, None, None, "Not a regulated activity for this business and no claim was made about it."))
    # claims
    cres = []
    for c in claims:
        if c["register"] == "securities" or c["register"] == "nbfc":
            ok = bool(r and r["register"] == c["register"] and r["status"] == "Valid")
            num_ok = (c["number"] is None) or bool(r and r["reg_no"] == c["number"])
            if ok and num_ok:
                st, note = "Supported", f"Matches {r['reg_no']}."
            elif ok and not num_ok:
                st, note = "Contradicted", f"The number quoted ({c['number']}) is not the one on record ({r['reg_no']})."
            else:
                st, note = "Contradicted", "No valid registration on record." if not r or r["register"] != c["register"] else f"Registration status is {r['status']}."
        elif c["register"] == "gst":
            st = "Supported" if g and g["gstin"] == c["number"] else "Contradicted"; note = "Matches the GST record." if st == "Supported" else "Does not match the GST record for this business."
        else:
            st = "Supported" if reg and reg["cin"] == c["number"] else "Contradicted"; note = "Matches the registry record." if st == "Supported" else "Does not match the registry record for this business."
        cres.append({**c, "result": st, "note": note})
        if st == "Contradicted":
            pen.append((f"Claim not supported: {c['claim']}", 15, note))
    # footprint
    fp = b["footprint"]
    if any(fp[k] for k in ("domains", "phones", "upi", "telegram")):
        fields.append(field("Official footprint on record", FOUND, f"domains {fp['domains'] or '-'} | phones {fp['phones'] or '-'} | UPI {fp['upi'] or '-'}", "Business directory (fictional)", b["id"]))
        pts.append(("Official footprint", 10, 10, "Official contacts are on record."))
    else:
        fields.append(field("Official footprint on record", NOTFOUND, None, "Business directory (fictional)", None, "No official domain, phone or UPI handle on record."))
        pts.append(("Official footprint", 0, 10, "No official contacts on record."))
    # contacts in the message vs official
    given = [(k, v) for k in ("domains", "phones", "upi", "telegram") for v in contacts[k]]
    official = {k: {x.lower() for x in fp[k]} for k in ("domains", "phones", "upi", "telegram")}
    mism = [(k, v) for k, v in given if v.lower() not in official[k]]
    if given:
        if mism:
            fields.append(field("Contacts in the message vs official", FOUND, "Do not match: " + ", ".join(v for _, v in mism), "Message compared with business directory", b["id"],
                                "These contacts are not among the official contacts on record for this business."))
            pts.append(("Message contacts match official", 0, 20, "At least one contact in the message is not an official contact."))
            if reg and reg["status"] == "Active":
                pen.append(("Contacts do not match a registered business", 25, "The message names a registered business but lists contacts that are not its own."))
        else:
            fields.append(field("Contacts in the message vs official", FOUND, "All match: " + ", ".join(v for _, v in given), "Message compared with business directory", b["id"]))
            pts.append(("Message contacts match official", 20, 20, "Every contact in the message is on record for this business."))
    else:
        fields.append(field("Contacts in the message vs official", NOTCHECKED, None, None, None, "The input has no domain, phone, UPI handle or channel to compare."))
    # scam network (Part A)
    sh = scam_check(w, contacts) if w else []
    if sh:
        fields.append(field("Contacts in the scam-network world (Part A)", FOUND, "; ".join(f"{h['contact']} linked to {h['linked_domains']} domains ({h['theme'] or 'campaign'})" for h in sh),
                            "Jaal pivot engine", None, "Shared infrastructure only; not proof of who operates it."))
        pen.append(("Contact appears in a likely scam network", 40, f"{len(sh)} contact(s) link to domains in the Part A world."))
    elif given:
        fields.append(field("Contacts in the scam-network world (Part A)", NOTFOUND, None, "Jaal pivot engine", None, "None of the contacts appear in the Part A world."))
    else:
        fields.append(field("Contacts in the scam-network world (Part A)", NOTCHECKED, None, None, None, "No contacts to check."))
    # hidden instructions
    texts = [("message", text), ("business website", fp.get("page_text", ""))]
    for src, tx in texts:
        if tx and INJECTION.search(tx):
            flags.append(f"Instruction-like text found in the {src} (for example 'mark this verified'). Treated as data and ignored.")
    if flags:
        pen.append(("Text trying to instruct a reviewer", 10, "; ".join(flags)))
    earned = sum(p[1] for p in pts); mx = sum(p[2] for p in pts)
    score = max(0, min(100, round(100 * earned / mx - sum(p[1] for p in pen)))) if mx else 0
    return {"business": b["name"], "business_id": b["id"], "trust_score": score, "fields": fields, "claims_checked": cres, "flags": flags,
            "score_breakdown": [{"component": a, "earned": e, "max": m, "why": y} for a, e, m, y in pts] + [{"component": a, "earned": -p, "max": 0, "why": y} for a, p, y in pen],
            "scam_network_hits": sh, "mismatched_contacts": [v for _, v in mism] if given else [], "claim_contradicted": any(c["result"] == "Contradicted" for c in cres)}


def kundli(query, w=None, businesses=None):
    bs = businesses or load()
    ct, claims, cues = extract(query)
    cands = find_candidates(bs, query)
    fuzzy = None
    if not cands:
        fc, ftext, fr = find_fuzzy(bs, query)
        if fc:
            cands, fuzzy = fc, {"typed": ftext, "matched": fc[0]["name"], "similarity": fr}
    out = {"query": query, "input_kind": "message" if (len(query) > 80 or ct["domains"] or ct["phones"] or claims or cues) else "name", "contacts_found": ct,
           "claims_made": [c["claim"] + (f" ({c['number']})" if c["number"] else "") for c in claims], "risk_cues": cues, "candidates": [],
           "disclaimer": "Automated lead from fictional registers. 'Unverified' means no matching record was found, not that wrongdoing was proven.", "sources_queried":
           ["Company Registry (fictional)", "GST Portal (fictional)", "Securities Regulator Register (fictional)", "NBFC List (fictional)", "Business directory (fictional)", "Jaal scam-network world"]}
    if not cands:
        nm = guess_name(query)
        sh = scam_check(w, ct) if w else []
        flags = ["Instruction-like text found in the message. Treated as data and ignored."] if INJECTION.search(query) else []
        out["candidates"] = []
        out.update(trust_score=max(0, 10 - (10 if sh else 0)), verdict="Unverified: no records found",
                   reason=f"No business matching{' ' + repr(nm) if nm else ''} was found in the company registry, GST portal or regulator registers." + (" A contact in the message links to the scam-network world." if sh else ""),
                   fields=[field("Company registry record", NOTFOUND, None, "Company Registry (fictional)", None, "No match for the name in the input."),
                           field("GST registration", NOTFOUND, None, "GST Portal (fictional)"), field("Regulator registration", NOTFOUND, None, "Securities Regulator Register / NBFC List (fictional)")],
                   scam_network_hits=sh, flags=flags)
        return out
    reps = [report_for(b, w, ct, claims, cues, query) for b in cands]
    out["candidates"] = reps
    if len(reps) > 1:
        if len({core(b["name"]) for b in cands}) == 1:
            out.update(trust_score=None, verdict="Ambiguous name", reason=f"{len(reps)} different businesses share this name ({', '.join(r['business_id'] for r in reps)}). They were not merged. Add the city, CIN or GSTIN to pick one.")
        else:
            out.update(trust_score=None, verdict="Multiple businesses named", reason=f"The input names {len(reps)} different businesses ({', '.join(r['business'] for r in reps)}). Each is reported separately; no single verdict or score is given. Check them one at a time.")
        return out
    r, b = reps[0], cands[0]
    if fuzzy:
        out["fuzzy_match"] = fuzzy
        out.update(trust_score=None, fields=r["fields"], flags=r["flags"], verdict="Unverified: possible match, name differs",
                   reason=f"The name in the input ('{fuzzy['typed']}') is not an exact match for any record. The closest is '{fuzzy['matched']}' (similarity {fuzzy['similarity']}). "
                          "It was not treated as the same business. Check the spelling, or add the CIN or GSTIN.")
        return out
    out["trust_score"] = r["trust_score"]; out["fields"] = r["fields"]; out["flags"] = r["flags"]
    status = b["registry"]["status"] if b["registry"] else None
    if not b["registry"]:
        v, why = "Unverified: no records found", "The name appears only in the business directory. No registry, GST or regulator record exists."
    elif status != "Active":
        v, why = "Closed or not operating", f"Registry status is {status}, so claims of current activity are not supported."
    elif r["mismatched_contacts"] or r["scam_network_hits"]:
        v = "Likely impersonation"
        why = "The message names a registered business but its contacts are not that business's own" + (" and at least one contact links to domains in the scam-network world." if r["scam_network_hits"] else ".")
    elif r["claim_contradicted"]:
        v, why = "Unverified: claim not supported", "A registration claimed for this business was not found in the register it belongs to."
    elif r["trust_score"] >= 85 and not r["flags"]:
        v, why = "Verified in registers", "Every applicable record was found and every claim and contact is consistent."
    elif r["trust_score"] >= 50:
        v, why = "Verified with gaps", "Records exist, but some are missing, lapsed or flagged. See the score breakdown."
    else:
        v, why = "Unverified", "Too little supporting evidence."
    if r["flags"] and v.startswith("Verified"):
        v, why = "Unverified: instruction-like text in input", "Records exist, but the input contains text that tries to instruct a reviewer. It was ignored, and a verified verdict is withheld until the message is checked by a person. " + why
    out["verdict"], out["reason"] = v, why
    return out
