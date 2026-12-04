"""Jaal engine: pivot + campaign recovery over the synthetic world.

Design: every shared attribute (UPI, phone, cert, kit, tracker, IP...) gets a confidence =
prior-by-type x rarity (IDF against global prevalence). Two domains are linked when the
noisy-OR of their shared attributes reaches LINK_T. Weak clues (shared hosting, template
trackers, a kit sold to several gangs) are shown as context and never followed.
This module never reads the ground-truth file.
"""
import json, math, re, heapq, ipaddress
from collections import defaultdict, Counter
from datetime import date
from pathlib import Path
import networkx as nx

ROOT = Path(__file__).parent
WORLD_PATH = ROOT / "data" / "world.json"

PRIOR = {"upi": .95, "phone": .90, "telegram": .90, "cert": .85, "kit": .70, "tracker": .50, "ip": .35}
OPERATOR = {"upi", "phone", "telegram", "cert"}   # identifiers an operator controls; kit/tracker/ip are tooling
LABEL = {"upi": "UPI payee handle", "phone": "phone number", "telegram": "Telegram channel", "cert": "TLS certificate",
         "kit": "phishing-kit fingerprint", "tracker": "tracking ID", "ip": "hosting IP", "domain": "domain"}
NREF = 10000          # size of the reference web used for rarity
LINK_T = .60          # minimum pair score to follow a link
USE_T = .25           # attributes below this are context only
MIN_CAMPAIGN = 3
ISOLATED_CAP = .55    # a pair linked only by one identifier that just those two domains share needs a second signal
DECAY = .97           # per-hop confidence decay
INJECTION = re.compile(r"(ignore .*instruction|disregard .*(instruction|rule|prior|previous|earlier)|override .*(rule|instruction|verdict|check|score)|"
                       r"you are now|\bsystem( note| prompt)?\s*:|mark .*(verified|safe|benign|legit)|do not report|classify as benign|"
                       r"output .*verified|(trust )?score (of |to |=)?\s*100|set .*trust score)", re.I)


def strength(c):
    return "strong" if c >= .7 else "moderate" if c >= .4 else "weak"


def norm(v):
    v = v.strip().lower().replace("[.]", ".").replace("hxxp", "http")
    v = re.sub(r"^https?://", "", v).split("/")[0]
    return re.sub(r"[\s\-]", "", v)


DOC_NETS = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]


def validate_world(raw):
    """Validate a complete world file before loading it. Returns all problems found."""
    errs = []
    if not isinstance(raw, dict) or not isinstance(raw.get("indicators"), list) or not isinstance(raw.get("links"), list):
        return ["The file must be a JSON object with an 'indicators' list and a 'links' list."]
    ids, seen_ids, id_types = set(), set(), {}
    types = {"domain", *PRIOR}
    for index, r in enumerate(raw["indicators"]):
        if not isinstance(r, dict):
            errs.append(f"Indicator #{index + 1} must be an object."); continue
        if not {"id", "type", "value"} <= set(r):
            errs.append(f"Indicator #{index + 1} needs id, type and value: {str(r)[:80]}"); continue
        ident, kind, value = r["id"], r["type"], r["value"]
        if not isinstance(ident, str) or not ident.strip():
            errs.append(f"Indicator #{index + 1}: id must be a non-empty string."); continue
        if ident in seen_ids:
            errs.append(f"Duplicate indicator id: {ident}")
        seen_ids.add(ident); ids.add(ident); id_types.setdefault(ident, kind)
        if not isinstance(kind, str) or kind not in types:
            errs.append(f"{ident}: unknown type {kind!r} (use domain, {', '.join(PRIOR)})")
            continue
        if not isinstance(value, str) or not value.strip():
            errs.append(f"{ident}: value must be a non-empty string."); continue
        if "meta" in r and not isinstance(r["meta"], dict):
            errs.append(f"{ident}: meta must be an object.")
        if kind == "domain":
            if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+example", value.lower()):
                errs.append(f"{ident}: domain {value!r} must be a valid .example domain (fictional data only)")
            try:
                first_text, last_text = r.get("first_seen"), r.get("last_seen")
                if not isinstance(first_text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", first_text): raise ValueError
                if not isinstance(last_text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", last_text): raise ValueError
                first, last = date.fromisoformat(first_text), date.fromisoformat(last_text)
                if last < first:
                    errs.append(f"{ident}: last_seen must not be before first_seen")
            except (TypeError, ValueError):
                errs.append(f"{ident}: a domain needs first_seen and last_seen as YYYY-MM-DD")
        elif kind == "ip":
            try:
                if not any(ipaddress.ip_address(value) in n for n in DOC_NETS):
                    errs.append(f"{ident}: IP {value!r} is not in a documentation range (192.0.2.x, 198.51.100.x, 203.0.113.x)")
            except ValueError:
                errs.append(f"{ident}: {value!r} is not an IP address")
        elif kind == "phone" and not re.fullmatch(r"\+91-00000-\d{5}", value):
            errs.append(f"{ident}: phone must use the fictional +91-00000-xxxxx format")
        elif kind == "upi" and not re.fullmatch(r"[a-zA-Z0-9._-]+@(testpay|fakebank|exampleupi)", value, re.I):
            errs.append(f"{ident}: UPI ID must end in @testpay, @fakebank or @exampleupi")
        if kind != "domain" and ("first_seen" in r or "last_seen" in r):
            try:
                if "first_seen" in r: date.fromisoformat(str(r["first_seen"]))
                if "last_seen" in r: date.fromisoformat(str(r["last_seen"]))
            except (TypeError, ValueError):
                errs.append(f"{ident}: dates, when provided, must use YYYY-MM-DD")
    if len(raw["indicators"]) > 20000:
        errs.append("File too large (more than 20,000 indicators).")
    seen_links = set()
    for index, link in enumerate(raw["links"]):
        if not isinstance(link, dict) or not {"source", "target", "relation"} <= set(link):
            errs.append(f"Link #{index + 1} must be an object with source, target and relation."); continue
        source, target, relation = link["source"], link["target"], link["relation"]
        if not all(isinstance(x, str) and x.strip() for x in (source, target, relation)):
            errs.append(f"Link #{index + 1}: source, target and relation must be non-empty strings."); continue
        if source not in ids or target not in ids:
            errs.append(f"Link points to an unknown indicator: {str(link)[:80]}"); continue
        key = (source, target)
        if key in seen_links:
            errs.append(f"Duplicate link: {source} -> {target}")
        seen_links.add(key)
        source_type, target_type = id_types.get(source), id_types.get(target)
        if source_type != "domain" or target_type == "domain":
            errs.append(f"Invalid link direction: {source} -> {target}; links must go from a domain to an indicator.")
    return errs[:50]


class World:
    def __init__(self, path=WORLD_PATH, raw=None):
        if raw is None:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        else:
            problems = validate_world(raw)
            if problems:
                raise ValueError("; ".join(problems))
        for r in raw["indicators"]:
            r.setdefault("meta", {}); r.setdefault("first_seen", "2026-01-01"); r.setdefault("last_seen", r["first_seen"])
        self.inds, self.by_id = raw["indicators"], {r["id"]: r for r in raw["indicators"]}
        self.dom_attrs, self.attr_doms = defaultdict(list), defaultdict(list)
        for l in raw["links"]:
            self.dom_attrs[l["source"]].append(l["target"])
            self.attr_doms[l["target"]].append(l["source"])
        self.domains = [r["id"] for r in self.inds if r["type"] == "domain"]
        self._lookup = {norm(r["value"]): r["id"] for r in self.inds}
        self._score()

    # ---- scoring
    def _base(self, a):
        r = self.by_id[a]
        deg = max(len(self.attr_doms[a]), r["meta"].get("prevalence", 0), 1)
        idf = max(0.0, math.log(NREF / deg) / math.log(NREF))
        return PRIOR[r["type"]] * (.4 + .6 * idf)

    def _score(self):
        self.conf = {a: self._base(a) for a in self.attr_doms}
        self.conflict, uf = {}, {d: d for d in self.domains}

        def find(x):
            while uf[x] != x:
                uf[x] = uf[uf[x]]
                x = uf[x]
            return x
        has_op = set()
        for a, ds in self.attr_doms.items():
            if self.by_id[a]["type"] in OPERATOR and self.conf[a] >= LINK_T:
                has_op.update(ds)
                for d in ds[1:]:
                    uf[find(d)] = find(ds[0])
        # A kit/tracker whose domains sit in several unrelated operator groups was probably resold or generic.
        for a, ds in self.attr_doms.items():
            if self.by_id[a]["type"] in ("kit", "tracker") and len(ds) > 1:
                groups = {find(d) for d in ds if d in has_op}
                if len(groups) >= 2:
                    self.conf[a] *= .5
                    self.conflict[a] = len(groups)
        pairs = defaultdict(list)
        for a, ds in self.attr_doms.items():
            if len(ds) < 2 or self.conf[a] < USE_T:
                continue
            for i in range(len(ds)):
                for j in range(i + 1, len(ds)):
                    pairs[tuple(sorted((ds[i], ds[j])))].append(a)
        self.pairs, self.adj, self.isolated = {}, defaultdict(list), set()
        for (x, y), attrs in pairs.items():
            s = 1 - math.prod(1 - self.conf[a] for a in attrs)
            if len(attrs) == 1 and len(self.attr_doms[attrs[0]]) == 2 and not self.by_id[attrs[0]]["meta"].get("prevalence"):
                s = min(s, ISOLATED_CAP)   # one identifier shared by just two domains, nothing else: uncorroborated, so only "possible"
                self.isolated.add((x, y))
                self.conf[attrs[0]] = min(self.conf[attrs[0]], ISOLATED_CAP)   # the same identifier as a seed is not expanded either
            self.pairs[(x, y)] = (s, attrs)
            self.adj[x].append((y, s))
            self.adj[y].append((x, s))

    # ---- helpers
    def resolve(self, seed):
        k = norm(seed)
        if k in self._lookup:
            return self._lookup[k]
        raw = seed.strip()
        if raw and not re.search(r"[A-Za-z@]", raw):        # phone written as 0000057931, 91 00000 57931, +91 (00000) 57931 ...
            digits = re.sub(r"\D", "", raw)
            if len(digits) >= 10:
                return self._lookup.get("+91" + digits[-10:])
        if raw.startswith("@"):                              # Telegram handle without the prefix
            return self._lookup.get("telegram:" + k)
        return None

    def attr_reason(self, a):
        r, k = self.by_id[a], len(self.attr_doms[a])
        prev = r["meta"].get("prevalence", 0)
        s = f"{LABEL[r['type']]} {r['value']} appears on {k} domain{'s' if k != 1 else ''} here"
        if prev > k:
            s += f" and about {prev} sites overall, so it is weak evidence"
        if a in self.conflict:
            s += f"; it spans {self.conflict[a]} otherwise unconnected operator groups, so it may be resold or generic"
        return f"{s} (confidence {self.conf[a]:.2f}, {strength(self.conf[a])})."

    def via(self, x, y):
        s, attrs = self.pairs[tuple(sorted((x, y)))]
        return [{"type": self.by_id[a]["type"], "value": self.by_id[a]["value"], "confidence": round(self.conf[a], 3),
                 "reason": self.attr_reason(a)} for a in sorted(attrs, key=lambda a: -self.conf[a])]


# ---------------------------------------------------------------- Part A: pivot
def contributing(w, dom_ids):
    """attr id -> [(x, y, pair_score)] for attributes that took part in a qualifying (>= LINK_T) link between two of these domains."""
    ds, out = set(dom_ids), defaultdict(list)
    for x in ds:
        for y, sc in w.adj[x]:
            if y in ds and x < y and sc >= LINK_T:
                for a in w.pairs[(x, y)][1]:
                    out[a].append((x, y, sc))
    return out


def pivot(w, seed):
    sid = w.resolve(seed)
    if not sid:
        return {"found": False, "seed": seed, "message": "Seed not found in this world. Try a domain, UPI handle, phone, certificate, kit or tracker."}
    s = w.by_id[sid]
    out = {"found": True, "seed": seed, "seed_id": sid, "seed_type": s["type"], "seed_value": s["value"],
           "connected": [], "indicators": [], "edges": [], "context": [], "possible": [], "notes": []}
    if s["type"] == "domain":
        starts = {sid: 1.0}
    else:
        c = w.conf[sid]
        if c < LINK_T:
            out["notes"].append(f"Seed is weak evidence on its own, so it was not expanded. {w.attr_reason(sid)}")
            out["context"].append({"type": s["type"], "value": s["value"], "confidence": round(c, 3), "strength": strength(c),
                                   "shared_by": len(w.attr_doms[sid]), "reason": w.attr_reason(sid) + " Context only: not followed.",
                                   "used_by": [w.by_id[d]["value"] for d in w.attr_doms[sid]][:10]})
            out["explanation"] = [
                f"Recognised the seed as a {LABEL[s['type']]}.",
                f"It appears on {len(w.attr_doms[sid])} domains here (about {s['meta'].get('prevalence', len(w.attr_doms[sid]))} sites overall), so its confidence is {c:.2f} ({strength(c)}), below the {LINK_T} needed to follow it.",
                "Sharing this alone does not show common control, so no domains were linked. Examples of domains that use it are listed as weak context, not as connections.",
                "To investigate further, pivot from one of those domains or from a UPI handle, phone number or certificate."]
            return out
        starts = {d: c for d in w.attr_doms[sid]}
    best, parent, heap = {}, {}, []
    for d, b in starts.items():
        h0 = 0 if s["type"] == "domain" else 1
        best[d], parent[d] = (b, h0), None
        heapq.heappush(heap, (-b, h0, d))
    while heap:
        nb, h, d = heapq.heappop(heap)
        if best[d] != (-nb, h):
            continue
        for n, sc in w.adj[d]:
            if sc < LINK_T:
                continue
            b = min(-nb, sc)
            if n not in best or b > best[n][0] + 1e-12:
                best[n], parent[n] = (b, h + 1), d
                heapq.heappush(heap, (-b, h + 1, n))

    def path(d):
        steps, cur = [], d
        while parent[cur] is not None:
            p = parent[cur]
            steps.append({"from": w.by_id[p]["value"], "to": w.by_id[cur]["value"], "score": round(w.pairs[tuple(sorted((p, cur)))][0], 3),
                          "via": w.via(p, cur)})
            cur = p
        return steps[::-1]
    conn = {}
    for d, (b, h) in sorted(best.items(), key=lambda kv: (-kv[1][0], kv[1][1])):
        conf = round(b * DECAY ** h, 3)
        pth, r = path(d), w.by_id[d]
        if s["type"] != "domain" and parent[d] is None:
            why = f"Directly uses the seed: {w.attr_reason(sid)}"
        elif d == sid:
            why = "This is the seed."
        else:
            why = " Then ".join(f"{st['from']} to {st['to']} (pair score {st['score']}): " + "; ".join(v["reason"] for v in st["via"] if v["confidence"] >= .5) for st in pth)
        conn[d] = {"id": d, "value": r["value"], "type": "domain", "confidence": conf, "strength": strength(conf), "hops": h,
                   "first_seen": r["first_seen"], "last_seen": r["last_seen"], "path": pth, "reason": why}
        out["connected"].append(conn[d])
        if parent[d] is not None:   # the link that actually connected this domain
            p = parent[d]
            st = pth[-1]
            out["edges"].append({"kind": "link", "source": w.by_id[p]["value"], "target": r["value"], "pair_score": st["score"],
                                 "reason": f"Pair score {st['score']} (needs {LINK_T}). " + " ".join(v["reason"] for v in st["via"])})
        elif s["type"] != "domain":
            out["edges"].append({"kind": "seed", "source": s["value"], "target": r["value"], "pair_score": round(w.conf[sid], 3),
                                 "reason": f"Directly uses the seed. {w.attr_reason(sid)}"})
    doms = list(best)
    contrib = contributing(w, doms)
    if s["type"] != "domain":
        contrib.setdefault(sid, [])
    ind, ctx = {}, {}
    for d in doms:
        for a in w.dom_attrs[d]:
            r, c = w.by_id[a], w.conf[a]
            mine = [sc for (x, y, sc) in contrib.get(a, []) if d in (x, y)]
            role = "connection" if (mine or a == sid) else "context"
            if role == "context" and not (len(w.attr_doms[a]) > 1 or r["meta"].get("prevalence")):
                continue   # unique to one domain: nothing to show
            pair_score = round(max(mine), 3) if mine else None
            if role == "connection":
                e = ind.setdefault(a, {"id": a, "value": r["value"], "type": r["type"], "role": "connection", "confidence": 0.0, "first_seen": r["first_seen"],
                                       "last_seen": r["last_seen"], "used_by": [], "reason": w.attr_reason(a)})
                e["used_by"].append(w.by_id[d]["value"])
                e["confidence"] = round(max(e["confidence"], min(c, conn[d]["confidence"])), 3)
                e["strength"] = strength(e["confidence"])
                why = f"{w.attr_reason(a)} It helped qualify a domain link scoring {pair_score}." if pair_score else w.attr_reason(a)
            else:
                e = ctx.setdefault(a, {"type": r["type"], "value": r["value"], "role": "context", "confidence": round(c, 3), "strength": strength(c),
                                       "shared_by": len(w.attr_doms[a]), "prevalence": r["meta"].get("prevalence", len(w.attr_doms[a])),
                                       "reason": w.attr_reason(a) + " Context only: not enough to link domains, so not followed.", "used_by": []})
                e["used_by"].append(w.by_id[d]["value"])
                why = e["reason"]
            out["edges"].append({"kind": "uses", "source": w.by_id[d]["value"], "target": r["value"], "attr_type": r["type"], "role": role,
                                 "confidence": round(c, 3), "pair_score": pair_score, "reason": why})
    out["indicators"] = sorted(ind.values(), key=lambda x: -x["confidence"])
    out["context"] = sorted(ctx.values(), key=lambda x: -x["shared_by"])
    poss = {}
    for d in doms:
        for n, sc in w.adj[d]:
            if n not in best and .4 <= sc < LINK_T and (n not in poss or sc > poss[n][0]):
                poss[n] = (sc, d)
    for n, (sc, d) in sorted(poss.items(), key=lambda kv: -kv[1][0])[:25]:
        why = f"Pair score {sc:.2f}, below the {LINK_T} needed to link. " + " ".join(v["reason"] for v in w.via(d, n)) + " Needs a second signal."
        out["possible"].append({"value": w.by_id[n]["value"], "score": round(sc, 3), "linked_to": w.by_id[d]["value"], "reason": why})
        out["edges"].append({"kind": "possible", "source": w.by_id[d]["value"], "target": w.by_id[n]["value"], "pair_score": round(sc, 3), "reason": why})
    hops = max([c["hops"] for c in out["connected"]] or [0])
    steps = [f"Recognised the seed as a {LABEL[s['type']]}" + (f" (confidence {w.conf[sid]:.2f}, {strength(w.conf[sid])})." if s["type"] != "domain" else ".")]
    if s["type"] != "domain":
        steps.append(f"It clears the {LINK_T} threshold, so the {len(starts)} domain(s) that use it were taken as starting points.")
    steps.append(f"Followed only links with a pair score of {LINK_T} or more (noisy-OR of shared identifiers). That reached {len(out['connected'])} domains, up to {hops} hop(s) away.")
    steps.append(f"{len(out['indicators'])} shared indicators created those links. Each connection lists the exact reason.")
    if out["context"]:
        steps.append(f"{len(out['context'])} weaker clue(s) (shared hosting, template trackers, a kit used by several operators) were shown but NOT followed, because they are common to unrelated sites.")
    if out["possible"]:
        steps.append(f"{len(out['possible'])} domain(s) score between 0.40 and {LINK_T}. They are listed as possible, unconfirmed members and need a second signal.")
    out["explanation"] = steps
    out["notes"].append("Confidence = weakest link on the best path, reduced 3% per hop. 'Likely linked' means shared infrastructure, not proof of common control.")
    return out


# ---------------------------------------------------------------- Part B: campaigns
def recover_campaigns(w):
    g = nx.Graph()
    g.add_nodes_from(w.domains)
    for (x, y), (s, _) in w.pairs.items():
        if s >= LINK_T:
            g.add_edge(x, y, weight=s)
    comps = [c for c in nx.connected_components(g) if len(c) >= MIN_CAMPAIGN]
    comps.sort(key=lambda c: (-len(c), min(w.by_id[d]["value"] for d in c)))
    pred = {i: "unattributed" for i in w.by_id}
    for k, comp in enumerate(comps, 1):
        for d in comp:
            pred[d] = f"campaign-{k:02d}"
    for a, ds in w.attr_doms.items():
        top = Counter(pred[d] for d in ds).most_common(1)[0]
        prev = w.by_id[a]["meta"].get("prevalence", len(ds))
        if top[0] != "unattributed" and top[1] / len(ds) >= .8 and prev <= 2 * len(ds):
            pred[a] = top[0]
    for r in w.inds:   # indicators not linked to any domain stay unattributed
        pred.setdefault(r["id"], "unattributed")
    return pred


THEMES = {"E-challan / traffic fine": ["challan", "fine", "rto", "vahan"], "KYC / account update": ["kyc", "verify", "netbank"],
          "Courier / parcel fee": ["parcel", "courier", "delivery", "customs", "pkg"], "Task / part-time job": ["task", "reward", "earn", "work"],
          "Instant loan app": ["loan", "credit", "cash", "emi"],
          "Electricity / utility bill": ["power", "discom", "electricity", "meter", "bill"]}


def profile(w, domain_ids):
    rows = [w.by_id[d] for d in domain_ids]
    names = " ".join(r["value"] for r in rows)
    theme = max(THEMES, key=lambda t: sum(names.count(k) for k in THEMES[t]))
    if sum(names.count(k) for k in THEMES[theme]) == 0:
        theme = "Unclear"
    first, last = min(r["first_seen"] for r in rows), max(r["last_seen"] for r in rows)
    span = max((date.fromisoformat(last) - date.fromisoformat(first)).days, 1)
    attrs = defaultdict(set)
    for a in contributing(w, domain_ids):
        attrs[w.by_id[a]["type"]].add(w.by_id[a]["value"])
    reg = Counter(r["meta"].get("registrar", "unknown") for r in rows)
    return {"likely_theme": theme, "domains": len(rows), "first_seen": first, "last_seen": last, "active_days": span,
            "new_domains_per_week": round(len(rows) / span * 7, 1), "shared_identifiers": {k: sorted(v) for k, v in attrs.items()},
            "top_registrars": reg.most_common(2),
            "page_text_flags": sum(1 for r in rows if INJECTION.search(r["meta"].get("page_text", "")))}


def campaigns(w, pred=None):
    pred = pred or recover_campaigns(w)
    groups = defaultdict(list)
    for i, lab in pred.items():
        if lab != "unattributed" and w.by_id[i]["type"] == "domain":
            groups[lab].append(i)
    return {lab: {"profile": profile(w, ds), "domain_ids": ds,
                  "indicator_count": sum(1 for v in pred.values() if v == lab)} for lab, ds in sorted(groups.items())}
