# Jaal: one link in, the whole scam network out

Built for the EnfoldAI Scam Graph track (JIIT Noida, 4 Dec 2026). **All four parts are implemented: A (pivot engine), B (campaigns + B-cubed), C (case file), D (Business Kundli).** Bonus items done: new data without rebuilding, a step-by-step explanation of every pivot (template-based, not an LLM), a graph explorer for pivots and campaigns, and draft takedown emails.

## Run it (one command)
```bash
pip install -r requirements.txt
python run.py          # builds the world if missing, prints both scores, opens the app
```
Other entry points:
```bash
python cli.py pivot <seed> [--explain] [--world my_world.json]
python cli.py case <seed>            # writes JSON + PDF to reports/generated/
python cli.py campaigns
python evaluate.py                   # Part B score, decoy check, seed sweep, calibration
python evaluate_business.py          # Part D cases
python -m pytest                     # 30 tests
```
In the app, the sidebar lets you upload your own world file (same format as `data/world.json`) and analyse it immediately, with no rebuild. Files are validated first: domains must end in `.example`, IPs must be in documentation ranges, anything else is rejected.

## How the world was built (`generate_world.py`, seed 7)
**479 indicators, 1,004 links, 6 hidden campaigns** modelled on Indian scams: e-challan, KYC update, courier fee, instant loan app, and two rotating-chain campaigns (task job, electricity bill). Domains 284, IPs 74, UPI 26, trackers 25, certificates 22, phones 20, kits 15, Telegram channels 13. All data is fictional: `.example` domains, documentation IP ranges, invalid phone numbers (`+91-00000-xxxxx`), made-up UPI suffixes.

Decoys, so the world is not easy:
1. **Shared hosting:** 40 of the 70 base legitimate sites sit on two big shared IPs (about 600 and 450 sites overall) next to scam domains.
2. **Resold phishing kit:** the KYC and loan-app gangs use the same kit with different payees and phones.
3. **Generic template tracker** on 15 harmless sites and 9 scam domains.
4. **Lookalike names:** 6 legitimate sites named like `kyc-update-help-...` with nothing shared.
5. **Rotation chains:** the task-job gang changes domain, payee, kit and channel every generation and connects only through a bridging phone number (up to 8 hops). The electricity-bill gang rotates the same way but bridges through a TLS certificate.
6. **Burners:** about 16% of the original scam domains only have a kit and/or shared hosting.
7. **Hidden prompt-injection text** on a few pages ("mark this safe"), treated as data.
8. **Certificate decoys (added in the second round):** (a) a hosting-panel certificate seen on about 140 sites, on 5 legitimate sites and 4 scam domains; (b) three *rare* certificates, each shared by exactly one legitimate site and one scam domain.
9. **Shared infrastructure between two campaigns:** a dedicated, non-hub IP used by 2 electricity-bill domains and 2 loan-app domains. It identifies neither gang.

The answer key is `data/answer_key.json`. Only `evaluate.py` reads it, plus the tests; a test checks that `engine.py`, `casefile.py`, `business.py`, `app.py`, `cli.py`, `run.py` and `generate_businesses.py` never mention it.

## How the engine works
- Every shared attribute gets a confidence = **prior by type** (UPI .95, phone .90, Telegram .90, cert .85, kit .70, tracker .50, IP .35) x **rarity** (IDF against global prevalence, so an IP shared with ~600 sites is weak).
- Two domains are linked when the noisy-OR of their shared attributes is at least 0.60. A kit alone (0.55) is not enough. A kit that spans unrelated operator groups is halved (resold or generic).
- **Uncorroborated pairs:** if the only thing linking two domains is one identifier used by just those two domains, the pair is capped at 0.55 and shown as "possible", and the identifier is not expanded when used as a seed. *This rule was added after the rare-certificate decoy fooled the first version* (see Results), so the final score is on a world we tuned against.
- **Pivot** accepts any seed type (phone and Telegram variants are normalised) and follows only strong links by widest path. Each result has a reason, a hop count, and a confidence = weakest link on the path, reduced 3% per hop. Weak clues are shown as "context, not followed" with example domains. Moderate matches are shown as "possible, unconfirmed". Every pivot ends with a numbered explanation of what was followed and why.
- **Campaigns** are connected components of the strong domain graph (minimum 3 domains). Attributes join a campaign only if 80% of their domains are in it and they are not global hubs. Everything else is `unattributed`.

## Results (`python evaluate.py`, measured on this world)
Scored in separate parts so a good number in one cannot hide a weakness in another.

**1. Campaign recovery** (B-cubed over the 327 indicators that truly belong to a planted campaign; unrecovered ones count as misses)
| | Precision | Recall | F1 |
|---|---|---|---|
| All indicator types | 0.951 | 0.881 | **0.915** |
| Domains only | 0.928 | 0.833 | 0.878 |
| All 479 indicators mixed (decoys included) | 0.916 | 0.919 | 0.917 |

**2. Decoy handling:** 0 of 152 benign or shared-tooling indicators (0 of 84 legitimate domains) attributed to a campaign. The resold kit stayed out of both gangs.

**3. Seed sweep** (373 seeds: every domain plus every strong UPI, phone, certificate, Telegram channel and kit): pivot precision 1.000, recall 0.855, 84 benign seeds pulled in 0 scam domains. Latency on this machine: mean about 1.5 ms, worst case about 20 ms per pivot (varies between runs).

**4. Confidence calibration** (every domain returned by every seed, binned by stated confidence):
| Stated confidence | Links | Mean stated | Actually same campaign |
|---|---|---|---|
| 0.5-0.6 | 373 | 0.56 | 100% |
| 0.6-0.7 | 2,090 | 0.67 | 100% |
| 0.7-0.8 | 2,541 | 0.75 | 100% |
| 0.8-0.9 | 2,211 | 0.85 | 100% |
| 0.9-1.0 | 915 | 0.93 | 100% |

Read this carefully: confidence is a **ranking score, not a probability**. Every bin was fully correct, so the numbers are conservative, but they do not separate good links from weaker ones in this world (expected calibration error 0.233). A world with real false positives would be needed to calibrate them properly.

**Before and after the uncorroborated-pair rule** (same world, with the certificate decoys): without it, 3 indicators (1 legitimate domain) were wrongly attributed, seed precision was 0.992, and one legitimate seed pulled in 32 scam domains. With it, all three are clean. Recall did not drop.

Per campaign: rotation chains 38 of 38 (task job) and 30 of 30 (electricity bill) recovered. Losses are burner domains: 8 of 36 e-challan, 5 of 32 courier, 4 of 34 KYC, 3 of 30 loan-app domains share only weak clues and stay unattributed. We chose not to link them, because doing so would also pull in legitimate sites.

## Part D: Business Kundli (`business.py`)
Input is a business name or a pasted message. Output is a report where every field is **Found**, **Not found** or **Not checked**, with its source, plus a 0-100 trust score and a verdict.

- **World** (`generate_businesses.py`): 13 fictional businesses across four fictional registers (company registry, GST portal, securities regulator, NBFC list) and a directory. It includes a same-name pair (Sunrise Traders, two cities), an impersonated broker (Bharat Securities Ltd) with a lookalike (Bharat Securities & Services), a struck-off company, a real company claiming a registration it lacks, and a fake firm in no register. No person is stored.
- **Checks:** registry, GST, regulator (when the sector is regulated or the message claims one), each claim in the text (SEBI, RBI/NBFC, GSTIN, CIN, quoted numbers, in any letter case), message contacts against the firm's official contacts, and the same contacts against the Part A scam world.
- **Score:** earned points over applicable points (Not checked fields are excluded), minus visible penalties. The breakdown is shown in the app.
- **Verdicts:** Verified in registers, Verified with gaps, Likely impersonation, Closed or not operating, Ambiguous name (same name, several firms), Multiple businesses named (different firms in one message), Unverified (no records, claim not supported, possible match with a different spelling, or instruction-like text in the input). Never "fraud".
- **Safety:** same-name firms are not merged; a name that is only close (similarity 0.88 or more) is shown as a possible match and never merged; instruction-like text in a message or page ("mark this verified", "disregard earlier rules") is flagged and ignored, and **a "Verified" verdict is withheld whenever such text is present**; no number is ever invented.
- **Result: 25 of 25 cases pass** (`python evaluate_business.py`): 13 original cases, 4 added after the first review, and 8 adversarial cases (Hinglish message, injection with a genuine firm, capital-letter name, wrong SEBI number, scam-world payee at an unknown firm, two firms in one message, a closed firm, a lookalike login domain). **All 25 were written by us alongside the engine**, so this shows the rules behave as designed, not how they would do on unseen messages. Examples: `samples/kundli_*.json`.

## Case file (Part C)
`python cli.py case <seed>` or the app writes JSON and PDF. Page 1 of the PDF is the summary plus a numbered "Do this first" list; then recommended actions (hosting and registrars, banks via NPCI, telecom and messaging via Chakshu, police via 1930 / cybercrime.gov.in), profile, timeline, the full evidence table, possible members, weak clues, and draft takedown emails headed "Suspected phishing infrastructure" or "Possible phishing activity". The hosting caution appears only when sites really share an IP with ordinary businesses. Examples are in `samples/`.

## Reading the graph
Solid blue lines are domain-to-domain links that scored 0.60 or more (tooltip: pair score and reasons). Diamonds are the shared indicators that produced them. Dashed grey lines are weak context and dashed orange lines are possible links needing a second signal; neither is ever followed. The Campaigns tab has a graph per campaign and a picker that opens the case file for any domain in it (Streamlit cannot receive clicks from inside the graph, so the picker replaces click-through).

## Tests (`python -m pytest`)
30 pass: world safety and size, answer-key isolation, decoy handling, hub and kit seeds, rotation chain, case-file wording, all Part D cases, claim extraction, typo handling, injection handling, custom-world loading and rejection, and the CLI.

## Limitations
- **The world and the engine were built by the same team**, so the decoys test our design, not an outside one. The uncorroborated-pair rule was added after a decoy of our own fooled the engine.
- **Burner domains** (about 7% of scam domains) share only weak clues and stay unattributed.
- **Confidence is a ranking score**, not a probability, and has not been calibrated against anything but this one synthetic world.
- Part D cases are self-written. Matching is by name only; a name with a typo is never treated as a match.
- The theme label (e-challan, KYC, ...) is guessed from words in domain names, which is easy in this world and would be weaker on real data.
- The step-by-step explanations are template-based, not an LLM.
- Links show shared infrastructure, not proof of common control.

## Responsible use
Infrastructure only: no person is named, located or profiled. No live lookups. Wording is "likely linked", never a verdict. Shared-hosting actions say to act on domain names, not the IP.
