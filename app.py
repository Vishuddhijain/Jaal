import json
from pathlib import Path
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network
from engine import World, pivot, campaigns, recover_campaigns, contributing, LINK_T
from casefile import build_case, to_pdf
from business import kundli

st.set_page_config(page_title="Jaal: trace a scam network", page_icon="\U0001f578\ufe0f", layout="wide")
ROOT = Path(__file__).parent

# Palette (warm paper tones): cream page, tan sidebar, amber accent, ink text
INK, MUTED, CREAM, TAN, AMBER, CARD = "#1b1d22", "#5b5a6b", "#faf6ec", "#d8cfb8", "#c2811e", "#ffffff"
st.markdown(f"""<style>
html, body, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{ background:{CREAM}; }}
[data-testid="stSidebar"] {{ background:{TAN}; border-right:1px solid {TAN}; }}
[data-testid="stSidebar"] * {{ color:{INK}; }}
h1, h2, h3, h4 {{ font-family: Georgia, "Times New Roman", serif !important; color:{INK}; letter-spacing:-0.01em; }}
.block-container {{ padding-top:3.6rem; max-width:1250px; }}
.jaal-hero {{ display:flex; align-items:baseline; gap:14px; border-bottom:1px solid {TAN}; padding-bottom:10px; margin-bottom:14px; }}
.jaal-hero .logo {{ font-family:Georgia,serif; font-size:2.3rem; font-weight:700; color:{INK}; }}
.jaal-hero .logo span {{ color:{AMBER}; }}
.jaal-hero .tag {{ color:{MUTED}; font-size:1.02rem; }}
.jaal-steps {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin:6px 0 16px; }}
.jaal-step {{ background:{CARD}; border:1px solid {TAN}; border-radius:10px; padding:12px 14px; }}
.jaal-step b {{ display:block; font-family:Georgia,serif; font-size:1.02rem; }}
.jaal-step i {{ font-style:normal; color:{AMBER}; font-weight:700; margin-right:6px; }}
.jaal-step p {{ margin:4px 0 0; color:{MUTED}; font-size:0.88rem; line-height:1.35; }}
.jaal-banner {{ background:{CARD}; border:1px solid {TAN}; border-left:6px solid {AMBER}; border-radius:8px; padding:14px 18px; margin:8px 0 14px; font-size:1.05rem; line-height:1.5; }}
.jaal-banner.good {{ border-left-color:#2e8b57; }} .jaal-banner.warn {{ border-left-color:#c0392b; }} .jaal-banner.calm {{ border-left-color:#6b7280; }}
[data-testid="stMetric"] {{ background:{CARD}; border:1px solid {TAN}; border-radius:10px; padding:10px 14px; }}
[data-testid="stMetricLabel"] p {{ color:{MUTED}; font-size:0.85rem; }}
[data-testid="stExpander"] {{ background:{CARD}; border:1px solid {TAN}; border-radius:10px; }}
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea, [data-baseweb="select"] > div {{ background:{CARD} !important; border-color:{TAN} !important; }}
.stButton > button, .stDownloadButton > button {{ border-radius:8px; border:1px solid {TAN}; background:{CARD}; color:{INK}; }}
.stButton > button:hover, .stDownloadButton > button:hover {{ border-color:{AMBER}; color:{AMBER}; }}
button[kind="primary"] {{ background:{AMBER} !important; color:#fff !important; border:none !important; }}
.stTabs [data-baseweb="tab-list"] {{ gap:6px; border-bottom:1px solid {TAN}; }}
.stTabs [data-baseweb="tab"] {{ font-size:1.0rem; font-weight:600; padding:8px 14px; border-radius:8px 8px 0 0; }}
.stTabs [aria-selected="true"] {{ color:{AMBER}; }}
.stTabs [data-baseweb="tab-highlight"] {{ background:{AMBER}; }}
[data-testid="stDataFrame"] {{ border:1px solid {TAN}; border-radius:8px; }}
[data-testid="stAlert"] {{ background:#fff8e6 !important; border:1px solid {TAN}; border-left:5px solid {AMBER}; border-radius:8px; }}
[data-testid="stAlert"] div {{ background:transparent !important; }}
[data-testid="stAlert"] *, [data-testid="stAlert"] p {{ color:{INK} !important; }}
@media (max-width:800px) {{ .jaal-steps {{ grid-template-columns:1fr 1fr; }} }}
</style>""", unsafe_allow_html=True)


def banner(text, tone=""):
    st.markdown(f'<div class="jaal-banner {tone}">{text}</div>', unsafe_allow_html=True)


@st.cache_resource
def get_world():
    return World()


@st.cache_resource
def world_from_bytes(b):
    return World(raw=json.loads(b.decode("utf-8")))


custom = False
w = get_world()
with st.sidebar:
    st.subheader("Bring your own data")
    up = st.file_uploader("Load a world file (JSON)", type="json", help="Same format as data/world.json: indicators + links. Fictional data only.")
    if up is not None:
        try:
            w = world_from_bytes(up.getvalue()); custom = True
            st.success(f"Using your file: {len(w.inds)} indicators, {len(w.domains)} domains. No rebuild needed.")
        except Exception as e:
            st.error(f"Could not load this file: {e}")
    if not custom:
        st.caption("Using the built-in world. Upload a JSON file to analyse new data instantly.")
    st.download_button("Download the built-in world (template)", (ROOT / "data" / "world.json").read_bytes(), file_name="world.json", mime="application/json")
    st.caption("Rules: domains end in .example, IPs are in documentation ranges, domains have first_seen and last_seen. Anything else is rejected.")

st.markdown('<div class="jaal-hero"><div class="logo"><span>\u25b2</span> Jaal</div><div class="tag">One scam link in. The whole operation out. A case file police can act on.</div></div>', unsafe_allow_html=True)
st.markdown(
    '<div class="jaal-steps">'
    '<div class="jaal-step"><b><i>1</i>Trace a link</b><p>Paste one domain, UPI ID or phone number. Jaal finds everything run by the same operation.</p></div>'
    '<div class="jaal-step"><b><i>2</i>See the campaigns</b><p>Every indicator in the world, grouped into the scam operations behind them.</p></div>'
    '<div class="jaal-step"><b><i>3</i>Get the case file</b><p>A plain-language summary and who should act on what. Download as PDF or JSON.</p></div>'
    '<div class="jaal-step"><b><i>4</i>Check a business</b><p>Paste a name or a suspicious message. See what the registers say, field by field.</p></div>'
    '</div>', unsafe_allow_html=True)
c1, c2, c3 = st.columns(3)
c1.metric("Indicators in world" + (" (your file)" if custom else ""), len(w.inds)); c2.metric("Domains", len(w.domains)); c3.metric("Live lookups", 0, help="Jaal never touches the internet. Everything here is a fictional world.")

tab1, tab2, tab3, tab5, tab4 = st.tabs(["1 \u00b7 Trace a link (Pivot)", "2 \u00b7 Campaigns", "3 \u00b7 Case file", "4 \u00b7 Business Kundli", "Safety & method"])
examples = [w.by_id[d]["value"] for d in w.domains[::40]]

with tab1:
    st.session_state.setdefault("seed_in", examples[0])
    st.markdown("#### Start with one suspicious item")
    seed = st.text_input("Paste a domain, UPI ID, phone number, certificate, kit hash, tracker or Telegram channel", key="seed_in")
    st.caption("No data handy? Click an example:")
    for col_, ex in zip(st.columns(len(examples[:4])), examples[:4]):
        col_.button(ex, key="ex_" + ex, use_container_width=True, on_click=lambda v=ex: st.session_state.update(seed_in=v))
    res = pivot(w, seed)
    if not res["found"]:
        st.warning(res["message"])
    else:
        n_conn, n_ind = len(res["connected"]), len(res["indicators"])
        if n_conn:
            banner(f"<b>Likely one operation.</b> Starting from <code>{res['seed_value']}</code>, Jaal found <b>{n_conn} connected domains</b> "
                   f"joined by <b>{n_ind} shared indicators</b> (payment IDs, phones, certificates). "
                   f"{len(res['context'])} weaker clue(s), such as shared hosting, were shown but <b>not</b> used to link anything.", "warn")
        else:
            banner("<b>No strong connections found.</b> Weak clues such as shared hosting are listed below but were deliberately not followed, "
                   "so ordinary websites are not pulled into a case.", "calm")
        for n in res["notes"]:
            st.info(n)
        with st.expander("How Jaal handled this seed, step by step", expanded=not res["connected"]):
            for i, line in enumerate(res.get("explanation", []), 1):
                st.markdown(f"{i}. {line}")
        a, b, c, d = st.columns(4)
        a.metric("Connected domains", len(res["connected"])); b.metric("Linking indicators", len(res["indicators"]))
        c.metric("Possible (unconfirmed)", len(res["possible"])); d.metric("Weak clues, not followed", len(res["context"]))
        st.caption("How to read the graph: round dots are websites, diamonds are the shared payment IDs, phones or certificates that tie them together. Solid lines are strong links; dashed lines are weak clues. Hover any item for the reason. Confidence runs from 0 to 1, where higher means stronger evidence.")
        if res["connected"]:
            sc1, sc2 = st.columns(2)
            show_ctx = sc1.checkbox("Show weak context (shared hosting, template trackers)", value=False)
            show_pos = sc2.checkbox("Show possible links (need a second signal)", value=False)
            net = Network(height="560px", width="100%", bgcolor="#ffffff", font_color="#1b1d22", cdn_resources="in_line")
            col = {"upi": "#c2811e", "phone": "#2e8b57", "telegram": "#8a5bb5", "cert": "#c0392b", "kit": "#9a7d0a", "tracker": "#1a8fa8", "ip": "#5566cc"}
            type_names = {"upi": "UPI ID", "phone": "Phone", "telegram": "Telegram channel", "cert": "Certificate", "kit": "Kit", "tracker": "Tracker", "ip": "IP"}
            tip = lambda t: t[:420]
            shown = set()
            for cn in res["connected"][:60]:
                is_seed = cn["value"] == res["seed_value"]
                net.add_node(cn["value"], label=cn["value"].split(".")[0], color="#c0392b" if is_seed else "#2f6fb5", size=30 if is_seed else 14,
                             title=tip(f"{cn['value']} | confidence {cn['confidence']} ({cn['strength']}), {cn['hops']} hops. {cn['reason']}"))
                shown.add(cn["value"])
            for e in res["edges"]:
                if e["source"] not in shown:
                    continue
                if e["kind"] in ("link", "seed") and e["target"] in shown:
                    net.add_edge(e["source"], e["target"], width=1 + 4 * e["pair_score"], color="#2f6fb5", title=tip(e["reason"]))
                elif e["kind"] == "uses" and e["role"] == "connection":
                    net.add_node(e["target"], label="", color=col[e["attr_type"]], shape="diamond", size=9, title=tip(e["reason"]))
                    net.add_edge(e["source"], e["target"], width=1, color="#9a9684", title=tip(e["reason"]))
                elif e["kind"] == "uses" and show_ctx:
                    net.add_node(e["target"], label=e["target"][:16], color="#8a8676", shape="dot", size=6, title=tip(e["reason"]))
                    net.add_edge(e["source"], e["target"], dashes=True, color="#b5b09c", title=tip(e["reason"]))
                elif e["kind"] == "possible" and show_pos:
                    net.add_node(e["target"], label=e["target"].split(".")[0], color="#d9822b", size=10, title=tip(e["reason"]))
                    net.add_edge(e["source"], e["target"], dashes=True, color="#d9822b", title=tip(e["reason"]))
            legend = " &nbsp; ".join(f'<span style="color:{color};font-size:1.1em">&#9670;</span> {name}' for kind, name in type_names.items() for color in [col[kind]])
            legend += ' &nbsp; <span style="display:inline-block;width:18px;border-top:2px solid #2f6fb5;vertical-align:middle"></span> followed &nbsp; <span style="display:inline-block;width:18px;border-top:2px dashed #8a8676;vertical-align:middle"></span> context / possible'
            st.markdown(f'<div style="font-size:0.82rem;line-height:1.8">{legend}</div>', unsafe_allow_html=True)
            graph_html = net.generate_html()
            graph_controls = """<div style="position:fixed;z-index:9999;top:10px;right:10px;display:flex;gap:6px"><button onclick="network.fit({animation:true})">Fit to screen</button><button onclick="network.setOptions({physics:{enabled:true,solver:'forceAtlas2Based'}});network.stabilize(150);network.fit({animation:true})">Reset layout</button></div><script>setTimeout(function(){if(window.network){network.fit({animation:true});}},500);</script>"""
            graph_html = graph_html.replace("</body>", graph_controls + "</body>")
            components.html(graph_html, height=580)
            st.subheader("Why is each domain connected?")
            table_rows = [{"Domain": x["value"], "Confidence": x["confidence"], "Hops": x["hops"], "Evidence": " * ".join(step["via"][0]["type"] + ": " + step["via"][0]["value"] for step in x["path"] if step.get("via")) or "Direct seed match"} for x in res["connected"]]
            st.dataframe(pd.DataFrame(table_rows), hide_index=True, use_container_width=True)
            for x in res["connected"]:
                with st.expander(f"Complete evidence * {x['value']}"):
                    st.write(x["reason"])
            st.subheader("Trace one connection, step by step")
            tgt = st.selectbox("Pick a connected domain", [x["value"] for x in res["connected"] if x["path"]] or ["(none)"], key="trace_pick")
            hit = next((x for x in res["connected"] if x["value"] == tgt), None)
            if hit and hit["path"]:
                st.caption(f"Confidence {hit['confidence']} ({hit['strength']}): the weakest link on this path, reduced 3% per hop.")
                for i, stp in enumerate(hit["path"], 1):
                    st.markdown(f"**Step {i}.** `{stp['from']}` to `{stp['to']}`: pair score **{stp['score']}** (needs {LINK_T}).")
                    for v in stp["via"]:
                        st.markdown(f"- {v['reason']}")
            st.subheader("Linking indicators")
            st.dataframe(pd.DataFrame([{"Type": x["type"], "Value": x["value"], "Confidence": x["confidence"], "Used by": len(set(x["used_by"])), "Reason": x["reason"]} for x in res["indicators"]]), hide_index=True)
            st.subheader("Timeline")
            wk = pd.Series([x["first_seen"] for x in res["connected"]]).pipe(pd.to_datetime).dt.to_period("W").astype(str).value_counts().sort_index()
            st.bar_chart(pd.DataFrame({"week": wk.index, "new domains": wk.values}), x="week", y="new domains")
        if res["possible"]:
            with st.expander(f"Possible members, unconfirmed ({len(res['possible'])})"):
                st.dataframe(pd.DataFrame(res["possible"]), hide_index=True)
        if res["context"]:
            with st.expander(f"Weak clues shown but not followed ({len(res['context'])})", expanded=not res["connected"]):
                st.dataframe(pd.DataFrame([{**{k: v for k, v in x.items() if k != "used_by"}, "examples (not followed)": ", ".join(x.get("used_by", [])[:5])} for x in res["context"]]), hide_index=True)

with tab2:
    pred = recover_campaigns(w)
    camps = campaigns(w, pred)
    banner(f"Jaal grouped the world into <b>{len(camps)} scam campaigns</b> using strong evidence only. Anything with only weak clues stays <b>unattributed</b> on purpose, so innocent sites are not accused.", "calm")
    for k, v in camps.items():
        p = v["profile"]
        with st.expander(f"{k}: {p['likely_theme']} ({p['domains']} domains, {v['indicator_count']} indicators)"):
            st.write(f"Active {p['first_seen']} to {p['last_seen']} · {p['new_domains_per_week']} new domains/week")
            st.json(p["shared_identifiers"], expanded=False)
    st.subheader("Campaign graph explorer")
    if camps:
        pick = st.selectbox("Campaign", list(camps), format_func=lambda k: f"{k}: {camps[k]['profile']['likely_theme']} ({camps[k]['profile']['domains']} domains)", key="camp_pick")
        ids = camps[pick]["domain_ids"]
        show_w = st.checkbox("Show weak shared infrastructure (hosting, template trackers)", value=False, key="camp_weak")
        net2 = Network(height="560px", width="100%", bgcolor="#ffffff", font_color="#1b1d22", cdn_resources="in_line")
        colr = {"domain": "#2f6fb5", "upi": "#c2811e", "phone": "#2e8b57", "telegram": "#8a5bb5", "cert": "#c0392b", "kit": "#9a7d0a", "tracker": "#1a8fa8", "ip": "#5566cc"}
        type_names = {"domain": "Domain", "ip": "IP", "upi": "UPI ID", "phone": "Phone", "cert": "Certificate", "kit": "Kit", "tracker": "Tracker", "telegram": "Telegram channel"}
        hub = max(ids, key=lambda d: len(w.adj[d]))
        visible_ids = list(ids[:120])
        if hub not in visible_ids:
            visible_ids[-1] = hub
        net2.set_options("""{"physics":{"barnesHut":{"gravitationalConstant":-9000,"centralGravity":0.15,"springLength":190,"springConstant":0.04},"minVelocity":0.75},"nodes":{"font":{"size":12,"face":"Arial","strokeWidth":2,"strokeColor":"#ffffff"}}}""")
        for d in visible_ids:
            r = w.by_id[d]
            is_hub = d == hub
            confidence = max((score for _, score in w.adj[d]), default=0)
            title = f"{r['value']}\n{'Campaign hub / representative domain' if is_hub else 'Campaign domain'}\nStrongest pair score: {confidence:.3f}\nFirst seen: {r['first_seen']} | Last seen: {r['last_seen']}"
            net2.add_node(r["value"], label=r["value"].split(".")[0][:22], color={"background": "#c0392b" if is_hub else colr["domain"], "border": "#1b1d22" if is_hub else colr["domain"]}, borderWidth=3 if is_hub else 1, size=27 if is_hub else 17, title=title, font={"size": 15 if is_hub else 12, "bold": is_hub})
        shown = {w.by_id[d]["value"] for d in visible_ids}
        contributing_links = contributing(w, visible_ids)
        for a, trip in contributing_links.items():
            ra = w.by_id[a]
            net2.add_node(ra["value"], label=ra["value"][:18], color=colr[ra["type"]], shape="diamond", size=11, title=f"{type_names[ra['type']]}: {ra['value']}\n{w.attr_reason(a)}")
            for x, y, pair_score in trip:
                for dd in (x, y):
                    if w.by_id[dd]["value"] in shown:
                        details = f"{w.attr_reason(a)}\nPair score: {pair_score:.3f} (strong link)"
                        net2.add_edge(w.by_id[dd]["value"], ra["value"], color=colr[ra["type"]], width=2, title=details)
        if show_w:
            for d in visible_ids:
                for a in w.dom_attrs[d]:
                    ra = w.by_id[a]
                    if ra["type"] in ("ip", "tracker") and a not in contributing_links and (len(w.attr_doms[a]) > 1 or ra["meta"].get("prevalence")):
                        net2.add_node(ra["value"], label=ra["value"][:18], color=colr[ra["type"]], shape="dot", size=8, title=f"{type_names[ra['type']]}: {ra['value']}\n{w.attr_reason(a)}\nWeak/contextual infrastructure")
                        net2.add_edge(w.by_id[d]["value"], ra["value"], dashes=True, color=colr[ra["type"]], width=1, title=f"{w.attr_reason(a)}\nWeak/contextual link; not used for campaign recovery")
        legend = " &nbsp; ".join(f'<span style="display:inline-block;width:10px;height:10px;background:{colr[k]};border-radius:50%"></span> {name}' for k, name in type_names.items())
        legend += ' &nbsp; <span style="display:inline-block;width:18px;border-top:2px solid #2f6fb5;vertical-align:middle"></span> strong &nbsp; <span style="display:inline-block;width:18px;border-top:2px dashed #8a8676;vertical-align:middle"></span> weak/context'
        st.markdown(f'<div style="font-size:0.8rem;line-height:1.8">{legend}</div>', unsafe_allow_html=True)
        graph_html = net2.generate_html()
        graph_controls = """<div style=\"position:fixed;z-index:9999;top:10px;right:10px;display:flex;gap:6px\"><button onclick=\"network.fit({animation:true})\">Fit to screen</button><button onclick=\"network.setOptions({physics:{enabled:true,solver:'forceAtlas2Based'}});network.stabilize(150);network.fit({animation:true})\">Reset layout</button></div><script>setTimeout(function(){if(window.network){network.fit({animation:true});}},500);</script>"""
        graph_html = graph_html.replace("</body>", graph_controls + "</body>")
        components.html(graph_html, height=580)
        st.caption("Colored diamonds are indicators; the outlined red node marks the campaign hub. Solid links are strong campaign evidence; dashed links are weak context.")
        dom_pick = st.selectbox("Open the case file for a domain in this campaign", [w.by_id[d]["value"] for d in ids], index=ids.index(hub), key="camp_case_pick")
        cs = build_case(w, dom_pick)
        st.write(cs["summary"])
        for i, line in enumerate(cs.get("do_first", []), 1):
            st.markdown(f"{i}. {line}")
        if cs.get("indicators"):
            import io
            b2 = io.BytesIO(); to_pdf(cs, b2)
            st.download_button("Download case file PDF", b2.getvalue(), file_name="jaal_campaign_case.pdf", mime="application/pdf", key="camp_pdf")
            st.download_button("Download case file JSON", json.dumps(cs, indent=2), file_name="jaal_campaign_case.json", mime="application/json", key="camp_json")
    sc = ROOT / "reports" / "b3_score.json"
    if sc.exists() and not custom:
        s = json.loads(sc.read_text())
        st.subheader("Self-score against the answer key (computed offline by evaluate.py)")
        r = s["campaign_recovery_all_types"]
        st.write(f"Campaign recovery (B-cubed, indicators that belong to a campaign): precision **{r['precision']}**, recall **{r['recall']}**, F1 **{r['f1']}**. "
                 f"Decoys wrongly attributed: {s['benign_wrongly_attributed']} of {s['benign_total']}. "
                 f"Seed sweep: pivot precision {s['seed_sweep']['mean_precision']}, max latency {s['seed_sweep']['max_ms']} ms.")

with tab3:
    seed2 = st.text_input("Seed for the case file", value=seed, key="case_seed")
    case = build_case(w, seed2)
    if not case.get("found"):
        st.warning(case["message"])
    else:
        st.write(case["summary"])
        if case.get("do_first"):
            st.subheader("Do this first")
            for i, line in enumerate(case["do_first"], 1):
                st.markdown(f"{i}. {line}")
        elif case.get("explanation"):
            st.subheader("How this seed was handled")
            for i, line in enumerate(case["explanation"], 1):
                st.markdown(f"{i}. {line}")
            if case.get("weak_context_not_used"):
                st.caption("Weak context, not followed: " + ", ".join(case["weak_context_not_used"][0].get("used_by", [])))
        for a in case.get("actions", []):
            with st.expander("Recommended action: " + a["who"]):
                st.write(a["what"])
                if a.get("caution"):
                    st.caption(a["caution"])
                st.write(a["targets"][:30])
                if a.get("email"):
                    st.text_area("Draft email", a["email"]["subject"] + "\n\n" + a["email"]["body"], height=220, key=a["who"])
        if case.get("indicators"):
            st.subheader("Indicators and evidence")
            st.dataframe(pd.DataFrame([{"Type": i["type"], "Value": i["value"], "Confidence": i["confidence"], "Strength": i["strength"], "First seen": i["first_seen"],
                                        "Last seen": i["last_seen"], "Evidence": i["evidence"]} for i in case["indicators"]]), hide_index=True)
            st.subheader("Timeline (new domains per week)")
            tl = pd.DataFrame(case["timeline"])
            st.bar_chart(tl, x="week", y="new_domains")
            st.dataframe(tl.assign(examples=tl["examples"].map(", ".join)), hide_index=True)
            if case.get("possible_members_unconfirmed"):
                with st.expander(f"Possible members, unconfirmed ({len(case['possible_members_unconfirmed'])})"):
                    st.caption("Score between 0.40 and 0.60. Not included above; each needs a second signal.")
                    st.dataframe(pd.DataFrame(case["possible_members_unconfirmed"])[["value", "score", "linked_to", "reason"]], hide_index=True)
            if case.get("weak_context_not_used"):
                with st.expander(f"Weak clues, not used to link anything ({len(case['weak_context_not_used'])})"):
                    st.dataframe(pd.DataFrame([{k: v for k, v in x.items() if k != "used_by"} for x in case["weak_context_not_used"]]), hide_index=True)
            for n in case.get("notes", []):
                st.caption(n)
            st.download_button("Download JSON", json.dumps(case, indent=2), file_name="jaal_case.json", mime="application/json")
            import io
            buf = io.BytesIO()
            to_pdf(case, buf)
            st.download_button("Download PDF", buf.getvalue(), file_name="jaal_case.pdf", mime="application/pdf")

with tab5:
    st.subheader("Business Kundli")
    st.caption("Paste a business name or a message. Every field is Found, Not found or Not checked, with its source. Fictional registers only.")
    cases = json.loads((ROOT / "data" / "business_cases.json").read_text(encoding="utf-8")) if (ROOT / "data" / "business_cases.json").exists() else []
    pick = st.selectbox("Try a sample", ["(write my own)"] + [f"{c['id']}: {c['title']}" for c in cases])
    default = next((c["input"] for c in cases if pick.startswith(c["id"])), "Alpha Wealth Advisors Pvt Ltd")
    q = st.text_area("Business name or pasted message", value=default, height=120, key=f"kq_{pick}")
    if q.strip():
        k = kundli(q, w)
        colr = {"Likely impersonation": "red", "Closed or not operating": "red", "Verified in registers": "green", "Verified with gaps": "orange"}.get(k["verdict"], "orange")
        tone = {"red": "warn", "green": "good"}.get(colr, "")
        banner(f"<b>{k['verdict']}.</b> {k['reason']}", tone)
        m1, m2 = st.columns(2)
        m1.metric("Trust score (0-100)", "n/a" if k["trust_score"] is None else k["trust_score"])
        m2.metric("Risk cues in text", len(k["risk_cues"]))
        if k["claims_made"]:
            st.write("Claims made:", ", ".join(k["claims_made"]))
        if k["risk_cues"]:
            st.write("Risk cues (observations, not a verdict):", ", ".join(k["risk_cues"]))
        for f in k.get("flags", []):
            st.warning(f)
        reps = k["candidates"] if len(k["candidates"]) > 1 else [k]
        for r in reps:
            if len(k["candidates"]) > 1:
                st.markdown(f"**Candidate {r['business_id']}: {r['business']}** (score {r['trust_score']})")
            icon = {"Found": "\u2705", "Not found": "\u274c", "Not checked": "\u26aa"}
            st.dataframe(pd.DataFrame([{"": icon[f["status"]], "Field": f["field"], "Status": f["status"], "Value": f["value"] or "", "Source": f["source"] or "", "Note": f["note"] or ""} for f in r["fields"]]), hide_index=True)
            if r.get("claims_checked"):
                st.dataframe(pd.DataFrame(r["claims_checked"])[["claim", "number", "result", "note"]], hide_index=True)
            if r.get("score_breakdown"):
                with st.expander("How the score was calculated"):
                    st.dataframe(pd.DataFrame(r["score_breakdown"]), hide_index=True)
        st.caption(k["disclaimer"])
        st.download_button("Download report (JSON)", json.dumps(k, indent=2), file_name="business_kundli.json", mime="application/json")

with tab4:
    st.markdown("""- Only `.example` domains, documentation IP ranges, invalid phone numbers and made-up UPI handles.
- Jaal maps infrastructure, never people.
- Wording is 'likely linked', never a verdict.
- Shared hosting, template trackers and resold kits are shown as weak context and never followed.
- Page text is data: hidden instructions such as 'mark this safe' are ignored and flagged.
- The ground-truth file is read only by the offline scorer.""")
