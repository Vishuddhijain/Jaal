"""Part C: evidence pack (JSON + PDF) with plain-language summary, timeline, actions and draft takedown emails.
Maps infrastructure only. No person is named, located or profiled."""
import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from engine import World, pivot, profile, INJECTION

DISCLAIMER = ("These are automated leads based on shared infrastructure in a fictional world. 'Likely linked' means indicators "
              "reuse the same fingerprints; it is not proof of who runs them. Please verify before acting.")


def _email(authority, subject, intro, items, seed):
    body = (f"Hello {authority} team,\n\n{intro}\n\n" + "\n".join(f"  - {i}" for i in items) +
            f"\n\nThese indicators were grouped starting from the seed {seed}. {DISCLAIMER}\n"
            "Please review and take whatever action your policy allows. To report a live incident, "
            "call 1930 or use cybercrime.gov.in.\n\nRegards,\nJaal analyst")
    return {"subject": subject, "body": body}


def build_case(w, seed):
    p = pivot(w, seed)
    if not p["found"]:
        return {"found": False, "message": p["message"]}
    dom_ids = [c["id"] for c in p["connected"]]
    if not dom_ids:
        return {"found": True, "seed": seed, "summary": "This seed is weak evidence on its own, so no network was built from it.",
                "pivot": p, "actions": [], "explanation": p.get("explanation", []), "notes": [DISCLAIMER],
                "weak_context_not_used": p["context"], "disclaimer": DISCLAIMER}
    prof = profile(w, dom_ids)
    ind = [{"type": "domain", "value": c["value"], "confidence": c["confidence"], "strength": c["strength"], "hops": c["hops"],
            "first_seen": c["first_seen"], "last_seen": c["last_seen"], "evidence": c["reason"]} for c in p["connected"]]
    ind += [{"type": i["type"], "value": i["value"], "confidence": i["confidence"], "strength": i["strength"], "first_seen": i["first_seen"],
             "last_seen": i["last_seen"], "evidence": i["reason"] + f" Used by {len(set(i['used_by']))} domains in this network."} for i in p["indicators"]]
    weeks = defaultdict(list)
    for c in p["connected"]:
        y, wk, _ = date.fromisoformat(c["first_seen"]).isocalendar()
        weeks[f"{y}-W{wk:02d}"].append(c["value"])
    timeline = [{"week": k, "new_domains": len(v), "examples": v[:3]} for k, v in sorted(weeks.items())]
    chain = max(c["hops"] for c in p["connected"])
    theme = prof["likely_theme"]
    ids = prof["shared_identifiers"]
    pays, phones = ids.get("upi", []), ids.get("phone", [])
    summary = (f"Starting from {p['seed_value']}, Jaal found {len(dom_ids)} websites that are likely part of one operation "
               f"(looks like: {theme}). They were first seen between {prof['first_seen']} and {prof['last_seen']}, about "
               f"{prof['new_domains_per_week']} new addresses a week. The addresses keep changing, but the sites reuse "
               f"{len(pays)} payment handle(s), {len(phones)} phone number(s) and {len(ids.get('kit', []))} site template(s), which is how they were linked. "
               + (f"Some sites are linked only through a chain of {chain} steps, so rotation alone will not hide them. " if chain >= 3 else "")
               + (f"{len(p['context'])} weaker clue(s) (such as shared hosting with ordinary sites) were NOT used to link anything." if p["context"] else "No weak clues were needed or used."))
    # ---- actions
    hosts = defaultdict(list)
    for d in dom_ids:
        for a in w.dom_attrs[d]:
            if w.by_id[a]["type"] == "ip":
                hosts[w.by_id[a]["meta"].get("provider", "unknown host")].append((w.by_id[d]["value"], w.by_id[a]["meta"].get("prevalence", 0) > 50))
    reg = defaultdict(list)
    for d in dom_ids:
        reg[w.by_id[d]["meta"].get("registrar", "unknown")].append(w.by_id[d]["value"])
    actions = []
    items = [f"{d} (on shared hosting: review the site, do not block the IP)" if sh else d for v in hosts.values() for d, sh in v]
    shared = sum(1 for v in hosts.values() for _, sh in v if sh)
    act = {"who": "Hosting providers and domain registrars", "what": "Review and suspend the listed domain names.",
                    "targets": sorted(set(items)), "registrars": {k: len(v) for k, v in reg.items()},
                    "email": _email("abuse", f"Suspected phishing infrastructure: {len(dom_ids)} domains for review",
                                    "Please review the domains below, which appear to be one suspected phishing operation.", sorted(set(items))[:40], p["seed_value"])}
    if shared:
        act["caution"] = f"{shared} listed site(s) share an IP with ordinary businesses. Act on domain names, never on the whole IP."
    actions.append(act)
    if pays:
        actions.append({"who": "Banks / payment service providers (via NPCI)", "what": "Review and flag these payee handles.", "targets": pays,
                        "email": _email("payments risk", "Possible phishing activity: payee handles for review", "Please review these payee handles.", pays, p["seed_value"])})
    contacts = phones + ids.get("telegram", [])
    if contacts:
        actions.append({"who": "Telecom operators and messaging platforms (report via Chakshu on Sanchar Saathi)", "what": "Review these numbers and channels.",
                        "targets": contacts, "email": _email("trust-and-safety", "Possible phishing activity: numbers and channels for review", "Please review these contacts.", contacts, p["seed_value"])})
    actions.append({"who": "Police / I4C (cybercrime.gov.in, helpline 1930)", "what": "Attach this case file to complaints about any of these sites and share it with the state cyber cell.",
                    "targets": [f"{len(dom_ids)} domains, {len(p['indicators'])} shared indicators"], "email": None})
    def _tops(t, n=3):
        return ", ".join(t[:n]) + (f" and {len(t) - n} more" if len(t) > n else "")
    do_first = []
    for a in actions:
        t = a["targets"]
        if a["who"].startswith("Police"):
            do_first.append(f"{a['who']}: file or attach this case file ({t[0]}).")
        else:
            do_first.append(f"{a['who']}: {a['what'].rstrip('.')} ({len(t)} item(s): {_tops(t)}).")
    flags = prof["page_text_flags"]
    notes = [DISCLAIMER]
    if flags:
        notes.append(f"{flags} page(s) contained hidden instruction-like text (for example 'mark this safe'). It was treated as data and ignored.")
    return {"found": True, "seed": seed, "seed_type": p["seed_type"], "summary": summary, "do_first": do_first, "profile": prof, "indicators": ind, "timeline": timeline,
            "actions": actions, "possible_members_unconfirmed": p["possible"], "weak_context_not_used": p["context"], "notes": notes,
            "method": "Edges are weighted by type and rarity; only links of 0.60 or more are followed; confidence is the weakest link on the best path, reduced 3% per hop."}


def _trunc(t, n=300):
    t = str(t)
    if len(t) <= n:
        return t
    cut = t[:n]
    k = max(cut.rfind(". "), cut.rfind("; "))
    return (cut[:k + 1] if k > n // 2 else cut.rsplit(" ", 1)[0]) + " [full chain in the JSON file]"


def to_pdf(case, path):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    ss = getSampleStyleSheet()
    small = ParagraphStyle("s", parent=ss["BodyText"], fontSize=7.5, leading=9)
    doc = SimpleDocTemplate(path if hasattr(path, "write") else str(path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
                            title="Jaal case file")
    esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    el = [Paragraph("Jaal case file", ss["Title"]), Paragraph(f"Seed: <b>{esc(case['seed'])}</b> &nbsp; Generated: {date.today().isoformat()}", ss["BodyText"]),
          Spacer(1, 6), Paragraph("Summary", ss["Heading2"]), Paragraph(esc(case["summary"]), ss["BodyText"]), Spacer(1, 6)]
    if case.get("actions"):
        el.append(Paragraph("Do this first", ss["Heading2"]))
        for i, line in enumerate(case.get("do_first", []), 1):
            el.append(Paragraph(f"<b>{i}.</b> {esc(line)}", ss["BodyText"]))
        for a in case["actions"]:
            if a.get("caution"):
                el.append(Paragraph(f"<i>Caution: {esc(a['caution'])}</i>", small))
        el += [PageBreak(), Paragraph("Recommended actions", ss["Heading2"])]
        for a in case["actions"]:
            el.append(Paragraph(f"<b>{esc(a['who'])}</b>: {esc(a['what'])}", ss["BodyText"]))
        pr = case["profile"]
        el += [Paragraph("Operation profile", ss["Heading2"]), Paragraph(
            f"Likely theme: {esc(pr['likely_theme'])}. Domains: {pr['domains']}. Active {pr['first_seen']} to {pr['last_seen']}. "
            f"New domains per week: {pr['new_domains_per_week']}.", ss["BodyText"]), Paragraph("Timeline", ss["Heading2"])]
        t = Table([["Week", "New domains", "Examples"]] + [[x["week"], x["new_domains"], Paragraph(esc(", ".join(x["examples"])), small)] for x in case["timeline"]],
                  colWidths=[25 * mm, 25 * mm, 125 * mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde6f2")), ("GRID", (0, 0), (-1, -1), .3, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 8)]))
        el += [t, PageBreak(), Paragraph("Indicators and evidence", ss["Heading2"])]
        rows = [["Type", "Value", "Conf.", "Evidence"]] + [[i["type"], Paragraph(esc(i["value"]), small), f"{i['confidence']:.2f}", Paragraph(esc(_trunc(i["evidence"])), small)] for i in case["indicators"]]
        t = Table(rows, colWidths=[16 * mm, 48 * mm, 12 * mm, 100 * mm], repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde6f2")), ("GRID", (0, 0), (-1, -1), .3, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 7.5), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        el.append(t)
        el += [PageBreak(), Paragraph("Draft takedown emails", ss["Heading2"])]
        for a in case["actions"]:
            if a.get("email"):
                el += [Paragraph(f"<b>To: {esc(a['who'])}</b>", ss["BodyText"]), Paragraph(f"Subject: {esc(a['email']['subject'])}", small),
                       Paragraph(esc(a["email"]["body"]).replace("\n", "<br/>"), small), Spacer(1, 8)]
        if case.get("possible_members_unconfirmed"):
            el.append(Paragraph("Possible members, unconfirmed (need a second signal)", ss["Heading2"]))
            for c in case["possible_members_unconfirmed"][:10]:
                el.append(Paragraph(esc(f"{c['value']} (score {c['score']}): " + _trunc(c["reason"], 220)), small))
        if case["weak_context_not_used"]:
            el.append(Paragraph("Weak clues not used to link anything", ss["Heading2"]))
            for c in case["weak_context_not_used"][:8]:
                el.append(Paragraph(esc(c["reason"]), small))
    if not case.get("actions") and case.get("explanation"):
        el.append(Paragraph("How this seed was handled", ss["Heading2"]))
        for line in case["explanation"]:
            el.append(Paragraph(esc(line), ss["BodyText"]))
        for c in case.get("weak_context_not_used", []):
            el.append(Paragraph(esc(f"Examples of sites using it (weak context, not followed): {', '.join(c.get('used_by', []))}"), small))
    for n in case.get("notes", []):
        el.append(Paragraph(esc(n), small))
    doc.build(el)


def write_case(seed, outdir="reports/generated", w=None):
    w = w or World()
    case = build_case(w, seed)
    if not case.get("found"):
        return case, None, None
    out = Path(outdir); out.mkdir(parents=True, exist_ok=True)
    stem = "case_" + "".join(ch if ch.isalnum() else "_" for ch in seed)[:40]
    (out / f"{stem}.json").write_text(json.dumps(case, indent=2), encoding="utf-8")
    to_pdf(case, out / f"{stem}.pdf")
    return case, out / f"{stem}.json", out / f"{stem}.pdf"
