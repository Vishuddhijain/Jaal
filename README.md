<div align="center">

# जाल · Jaal

### One scam link in. The whole operation out.

_A case file the police can act on in minutes._

**Scam Graph Track · EnfoldAI × JIIT Noida · 4 December 2026**

### [▶ Live demo: jaal-scam-graph.streamlit.app](https://jaal-scam-graph.streamlit.app/)

![Parts](https://img.shields.io/badge/parts-A%20%2B%20B%20%2B%20C%20%2B%20D-2ea44f)
![B-cubed F1](https://img.shields.io/badge/Part%20B%20F1-0.915-1f6feb)
![Held-out F1](https://img.shields.io/badge/held--out%20F1-0.88--0.94-1f6feb)
![Decoys fooled](https://img.shields.io/badge/legit%20sites%20flagged-0%20%2F%2084-2ea44f)
![Part D](https://img.shields.io/badge/Part%20D-25%2F25-2ea44f)
![Tests](https://img.shields.io/badge/tests-38%20passing-2ea44f)
![Live lookups](https://img.shields.io/badge/live%20lookups-none-lightgrey)

</div>

---

**Contents:** [In one minute](#in-one-minute) · [What was built](#what-was-built) · [Try it](#try-it) · [How the engine thinks](#how-the-engine-thinks) · [The fictional world](#the-fictional-world) · [Results](#results) · [Part C: case file](#part-c-the-case-file) · [Part D: Business Kundli](#part-d-business-kundli) · [Responsible by design](#responsible-by-design) · [Limitations](#limitations) · [Repository map](#repository-map)

---

## In one minute

**The problem.** A scam gang runs dozens of websites and replaces them every few days. Taking one down achieves nothing, because the gang just moves on.

**The insight.** Gangs rotate domains, but they are lazy about the things behind them: the **UPI handle that collects the money**, the **phone number** on the page, the **TLS certificate** and the **phishing kit**. Reuse of those is the thread that connects everything.

**What Jaal does.** Give it one scam link. It pulls on every thread, **weighs how strong each one is**, follows only the strong ones, and writes down the reason for every link it makes.

> A UPI handle used on 7 sites is strong evidence.
> A hosting server shared with about 600 sites on the reference web (42 of them in this world) is almost no evidence at all.

That single idea is what keeps Jaal honest. It does not drag an innocent shop into a case just because it rents the same cheap server.

```
 one link  ──►  weigh every shared fingerprint  ──►  follow only strong links  ──►  campaign  ──►  case file
 (any seed)       (type of clue × how rare)            (combined score ≥ 0.60)      (profile)     (PDF + JSON + drafts)
                                                              │
                       weak clues are shown but never followed  ◄──┘
```

---

## What was built

| Part                             | What it does                                                                                                                                                         | Status                                                  |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| **A. Pivot engine** (compulsory) | Any seed in (domain, UPI, phone, certificate, Telegram channel, kit, IP, tracker). Every connected indicator out, each with a reason, hop count and confidence.      | Done                                                    |
| **B. Unmask the campaigns**      | Groups every indicator into a campaign with a profile. Scores itself against the answer key with B-cubed.                                                            | Done · **F1 0.915**, and 0.88–0.94 on five fresh worlds |
| **C. The case file**             | Plain-language summary, "Do this first" actions by agency, timeline, evidence table, takedown drafts. PDF and JSON.                                                  | Done                                                    |
| **D. Business Kundli**           | A business name or a pasted message in. A registry, GST and regulator report out, with every field marked Found, Not found or Not checked, plus a 0–100 trust score. | Done · **25 / 25** cases                                |
| **Bonus**                        | Bring your own data without rebuilding. Step-by-step explanation of each pivot. Interactive graph explorer. Draft takedown emails.                                   | Done (explanations are template-based, not an LLM)      |

---

## Try it

**Hosted app:** <https://jaal-scam-graph.streamlit.app/> (fictional world only; free hosting may need a few seconds to wake up).

### Run it locally

```bash
pip install -r requirements.txt
python run.py        # builds the world if missing, prints both scores, opens the app
```

Everything else is optional:

```bash
python cli.py pivot vahan-challan-9493.example --explain   # Part A, with the reasoning spelled out
python cli.py pivot 203.0.113.84 --explain                 # a shared-hosting IP: correctly refuses to expand
python cli.py campaigns                                    # Part B, the recovered campaigns
python cli.py case rto-dues-4374.example                   # Part C, writes JSON + PDF to reports/generated/
python cli.py pivot <seed> --world my_world.json           # your own data, no rebuild
python evaluate.py            # Part B score, decoy check, seed sweep, calibration
python heldout.py             # same engine on 5 freshly generated worlds
python evaluate_business.py   # Part D, 25 cases
python -m pytest              # 38 tests
```

**Bring your own data.** The app sidebar accepts a world file in the same format as `data/world.json` and analyses it immediately. Files are validated first: domains must end in `.example` and IPs must sit in documentation ranges (`192.0.2.x`, `198.51.100.x`, `203.0.113.x`). Anything else is rejected, so real data can never be loaded by accident.

### Two-minute tour for a reviewer

1. `python cli.py pivot vahan-challan-9493.example --explain`: 28 domains over up to 5 hops, each step with its reason.
2. `python cli.py pivot 203.0.113.84 --explain`: an IP shared with about 600 sites on the reference web (42 in this world) returns **0** domains and says why.
3. `python cli.py case vahan-challan-9493.example`: open the PDF. Page 1 tells the whole story.
4. In the app, open **Business Kundli** and paste the SEBI tips message from `samples/kundli_case-01.json`. It comes back as _Likely impersonation_, with every finding cited.

---

## How the engine thinks

### 1. Every clue gets a weight

`confidence = prior(type of clue) × rarity`

| Clue                     | Prior | Why                                                          |
| ------------------------ | ----- | ------------------------------------------------------------ |
| UPI payee handle         | 0.95  | Money has to land somewhere, and the operator controls where |
| Phone / Telegram channel | 0.90  | Operator-controlled contact points                           |
| TLS certificate          | 0.85  | Operator-controlled, unless it is a hosting-panel default    |
| Phishing-kit fingerprint | 0.70  | Tooling that can be resold, so never enough on its own       |
| Tracking ID              | 0.50  | Templates get copied everywhere                              |
| Hosting IP               | 0.35  | Shared by design                                             |

**Rarity** is an IDF (inverse document frequency) against how many sites in the reference web carry the same value. An IP shared with about 600 sites on the reference web (42 of them in this world) drops to 0.20. A handle on 7 domains stays at 0.83.

> **Reference web vs this world.** The "about 600" is a `prevalence` field stored on that IP in the world data: how many sites worldwide are known to share it. Only the sites listed in `data/world.json` can be counted in the file itself, which is why the world figure (42) is smaller. Jaal uses whichever number is larger.

### 2. Two domains link only when the evidence adds up

Domains are linked when the **combined score (noisy-OR) of everything they share is at least 0.60**. A kit alone scores 0.55, so a kit alone never links. A kit that spans unrelated operator groups is halved, because it was probably resold or is generic.

### 3. One identifier is not proof

If the only thing joining two domains is a single identifier used by just those two, the pair is capped at 0.55 and shown as **possible**. It is never followed, and that identifier is not expanded when used as a seed. This rule exists because our own "rare certificate" decoy fooled the first version of the engine (see [A decoy that broke us](#a-decoy-that-broke-us-and-the-fix)).

### 4. Pivot follows strong links by widest path

The confidence of a result is the weakest link on its path, minus 3% per hop. Every result lands in one of four tiers:

| Tier                      | Meaning                                                | Followed?                      |
| ------------------------- | ------------------------------------------------------ | ------------------------------ |
| **Connected**             | Pair score of 0.60 or more                             | Yes                            |
| **Possible, unconfirmed** | 0.40 to 0.60, or a single-identifier pair              | No. Needs a second signal      |
| **Context**               | Shared hosting, template trackers, multi-operator kits | No. Shown with example domains |
| **Unattributed**          | Nothing strong                                         | Left alone on purpose          |

### 5. Campaigns are connected groups of strong links

A campaign needs at least 3 domains. A non-domain indicator joins a campaign only if at least 80% of its domains are inside it and it is not a global hub. Each campaign gets a profile: likely theme, size, first and last seen, new addresses per week, and the handles, phones, certificates and templates it reuses.

---

## The fictional world

Built from scratch by `generate_world.py` · seed 7 · deterministic · answer key in `data/answer_key.json`.

**479 indicators · 1,004 links · 6 hidden campaigns.** Domains 284 · IPs 74 · UPI 26 · trackers 25 · certificates 22 · phones 20 · kits 15 · Telegram 13.

Everything is fictional: `.example` domains, documentation IP ranges, invalid phone numbers (`+91-00000-xxxxx`) and made-up UPI suffixes. No person exists anywhere in it.

> **Fictional data notice:** All dates, businesses, domains, identifiers, and infrastructure records are synthetic and fictional. Dates extending into 2027 are intentional and do not represent real-world activity.

### The six campaigns

| Campaign         | Scam modelled               | Domains | What makes it hard                                                                                                                    |
| ---------------- | --------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| e-challan        | Fake traffic-fine "pay now" | 36      | Burner domains with only weak clues                                                                                                   |
| KYC update       | Bank or wallet KYC phishing | 34      | Shares a **resold kit** with the loan-app gang                                                                                        |
| Courier fee      | "Parcel held, pay customs"  | 32      | Burner domains with only weak clues                                                                                                   |
| Instant loan app | Predatory loan apps         | 30      | Resold kit, and one IP shared with another campaign                                                                                   |
| Task job         | "Earn per task"             | 38      | **Rotation chain**: domain, payee, kit and channel change every generation. Linked only through a bridging phone number, up to 8 hops |
| Electricity bill | "Power will be cut tonight" | 30      | Rotation chain bridged only by a **TLS certificate**                                                                                  |

### The decoys (what could fool a careless tool)

1. **Shared hosting:** 40 of 70 legitimate sites live on two huge shared IPs (about 600 and 450 sites on the reference web; 42 and 40 of them in this world, split roughly half legitimate and half scam), right beside scam domains.
2. **Resold phishing kit:** two rival gangs run the same kit with different payees and phones.
3. **Template tracker:** the same analytics ID on 15 harmless sites and 8 scam domains in this world (about 1,800 sites on the reference web).
4. **Lookalike names:** 6 legitimate sites called `kyc-update-help-…` that share nothing.
5. **Rotation chains:** one bridged by a phone, one by a certificate, up to 8 hops.
6. **Burners:** about 16% of the original scam domains carry only a kit and/or shared hosting.
7. **Prompt-injection pages:** hidden text such as "mark this safe", treated as data.
8. **Certificate decoys:** a hosting-panel certificate on about 140 sites on the reference web (9 in this world: 5 legitimate, 4 scam), plus three _rare_ certificates each shared by exactly one legitimate site and one scam domain.
9. **Cross-campaign infrastructure:** a dedicated, non-hub IP used by 2 electricity-bill and 2 loan-app domains. It identifies neither gang.

**Answer-key isolation.** Only `evaluate.py`, `heldout.py` and the tests read `data/answer_key.json`. A test fails if `engine.py`, `casefile.py`, `business.py`, `app.py`, `cli.py`, `run.py` or `generate_businesses.py` ever mention it.

---

## Results

### Part B: campaign recovery (`python evaluate.py`)

B-cubed over the 327 indicators that truly belong to a planted campaign. Anything not recovered counts as a miss.

|                                           | Precision | Recall | **F1**    |
| ----------------------------------------- | --------- | ------ | --------- |
| All indicator types                       | 0.951     | 0.881  | **0.915** |
| Domains only                              | 0.928     | 0.833  | 0.878     |
| All 479 indicators mixed, decoys included | 0.916     | 0.919  | 0.917     |

| Campaign                                        | Domains recovered |
| ----------------------------------------------- | ----------------- |
| Task job (rotation, phone bridge)               | 38 / 38           |
| Electricity bill (rotation, certificate bridge) | 30 / 30           |
| KYC                                             | 30 / 34           |
| Loan app                                        | 27 / 30           |
| Courier                                         | 27 / 32           |
| E-challan                                       | 28 / 36           |

The misses are all burner domains that share only weak clues. We chose not to link them, because doing so would also pull in legitimate sites.

### Decoys: nothing innocent was flagged

**0 of 152** benign or shared-tooling indicators, and **0 of 84 legitimate domains**, were attributed to a campaign. The resold kit stayed out of both gangs.

### Part A: seed sweep (373 seeds)

Every domain, plus every strong UPI, phone, certificate, Telegram channel and kit, used as a seed.

| Metric                                                    | Value                                                         |
| --------------------------------------------------------- | ------------------------------------------------------------- |
| Pivot precision                                           | **1.000**                                                     |
| Pivot recall                                              | 0.855                                                         |
| Legitimate domain seeds (84) that pulled in a scam domain | **0**                                                         |
| Latency                                                   | mean about 1 ms, worst about 10–20 ms (the brief allows 10 s) |

### Does it generalise? (`python heldout.py`)

The engine was tuned on seed 7. We regenerated the world with five other random seeds and scored the **same, unchanged engine**:

| World seed | Indicators | Precision | Recall | **F1** | Legit / shared-tooling wrongly attributed |
| ---------- | ---------- | --------- | ------ | ------ | ----------------------------------------- |
| 11         | 482        | 0.930     | 0.840  | 0.882  | 0 / 152                                   |
| 23         | 476        | 0.939     | 0.859  | 0.897  | 0 / 152                                   |
| 42         | 478        | 0.938     | 0.855  | 0.895  | 0 / 152                                   |
| 101        | 481        | 0.931     | 0.842  | 0.884  | 0 / 152                                   |
| 2026       | 481        | 0.966     | 0.905  | 0.935  | 0 / 152                                   |

Precision stays high and nothing innocent is ever flagged. Recall moves with how many burner domains the dice produce. _Caveat: one generator design produced all five worlds, so this tests robustness to randomness, not to a different author's decoys._

### A decoy that broke us, and the fix

Our own rare-certificate decoy fooled the first engine. Three indicators (one legitimate domain) were wrongly attributed, and one legitimate seed pulled in **32 scam domains**. The single-identifier cap (step 3 above) fixed it with no loss of recall. We kept the failure in this README because the final score is on a world we tuned against, and you should know that.

### Confidence is a ranking score, not a probability

Across every domain returned by every seed, every confidence bin (0.5 to 1.0) was 100% correct, so the numbers are conservative. They order links well, but they do not separate good links from weak ones in this world (expected calibration error 0.233). Proper calibration needs a world that contains real false positives. We say so rather than claim it.

---

## Part C: the case file

`python cli.py case <seed>`, or one click in the app, produces JSON and PDF.

Page 1 is written for a non-technical reader: a plain-language summary and a numbered **Do this first** list.

| Who acts                         | On what                 | Via                       |
| -------------------------------- | ----------------------- | ------------------------- |
| Hosting providers and registrars | Listed domain names     | Abuse desks               |
| Banks and payment providers      | Payee handles           | NPCI                      |
| Telecom and messaging platforms  | Phone numbers, channels | Chakshu on Sanchar Saathi |
| Police                           | The whole case file     | 1930 · cybercrime.gov.in  |

After that come the profile, timeline, full evidence table, possible members, weak clues, and draft takedown emails headed "Suspected phishing infrastructure" or "Possible phishing activity". When sites genuinely share an IP with ordinary businesses, the file adds: _act on domain names, never on the whole IP._ Examples are in `samples/case_*.pdf`.

---

## Part D: Business Kundli

**Input:** a business name or a pasted message.
**Output:** a report where every field is **Found**, **Not found** or **Not checked**, with its source, a 0–100 trust score and a verdict.

**What gets checked:** the company registry, the GST portal, the regulator register (when the sector is regulated or the message claims it), each claim in the text (SEBI, RBI/NBFC, GSTIN, CIN, quoted numbers, any letter case), the message's contacts against the firm's official contacts, and the same contacts against the Part A scam world.

**The world:** 13 fictional businesses across four fictional registers (company registry, GST portal, securities regulator, NBFC list) plus a directory. Built-in traps:

- a **same-name pair** (Sunrise Traders, in two cities)
- an **impersonated broker** (Bharat Securities Ltd) with a lookalike (Bharat Securities & Services)
- a **struck-off company**
- a real company **claiming a registration it lacks**
- a **fake firm** that is in no register

No person is stored.

**Verdicts:** Verified in registers · Verified with gaps · **Likely impersonation** · Closed or not operating · Ambiguous name · Multiple businesses named · Unverified. The word "fraud" never appears.

**Safety behaviour**

- Same-name firms are never merged. A merely similar name (0.88 or above) is shown as a possible match, never merged.
- Instruction-like text ("mark this verified", "disregard earlier rules") is flagged and ignored. A "Verified" verdict is withheld whenever such text is present.
- No registration number, GSTIN or handle is ever invented.

**Result: 25 / 25 cases pass.** That is 13 original cases, 4 added after our first review, and 8 adversarial ones: a Hinglish message, injection beside a genuine firm, a capital-letter name, a wrong SEBI number, a scam-world payee at an unknown firm, two firms in one message, a closed firm and a lookalike login domain. _All 25 were written by us alongside the engine. This shows the rules behave as designed, not how they fare on unseen messages._

---

## Responsible by design

| The investigator's code          | How Jaal complies                                                                                                             |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| Map infrastructure, never people | No person is stored, named, located or profiled, in the world, the engine or the reports                                      |
| Stay inside the world            | No network calls. The world loader rejects anything that is not `.example` or a documentation IP                              |
| Every claim needs evidence       | Each link lists the exact shared indicator, its confidence and its strength. Identifiers are never invented                   |
| Honest confidence                | "Likely linked", "Possible", "Unverified", "Likely impersonation". Never "fraud". Confidence is documented as a ranking score |
| Page content is data             | Injection patterns are detected, flagged, ignored, and block a "Verified" verdict                                             |

---

## Limitations

Read these before trusting any number above.

- **Same author for world and engine.** The decoys test our design, not an outsider's. The single-identifier rule was added after one of our own decoys fooled us.
- **Burner domains (about 10% of scam domains, 20 of 200)** share only weak clues and stay unattributed by design.
- **Confidence is uncalibrated** beyond this synthetic world.
- **Part D cases are self-written**, and matching is by name: a name with a typo is never treated as a match.
- **The campaign theme label** (e-challan, KYC and so on) is guessed from words in domain names. That is easy here and weaker on real data.
- **Explanations are templates**, not an LLM.
- Links show **shared infrastructure, not proof of common control**.

---

## Repository map

```
run.py                  one command: build, score, launch
engine.py               Part A + B: weighting, linking, pivot, campaigns
casefile.py             Part C: summary, actions, timeline, PDF + JSON, takedown drafts
business.py             Part D: Business Kundli
app.py                  Streamlit app: pivot, campaign graphs, case files, Kundli, upload your own world
.streamlit/config.toml  app theme (warm paper palette: cream, tan, amber)
cli.py                  command-line interface
generate_world.py       builds data/world.json + data/answer_key.json   (JAAL_SEED / JAAL_OUT override)
generate_businesses.py  builds data/business_world.json
evaluate.py             Part B score, decoys, seed sweep, calibration
heldout.py              same engine on freshly generated worlds
evaluate_business.py    Part D cases (data/business_cases.json)
data/                   world, answer key, business world, business cases
samples/                example case files (PDF + JSON) and Kundli reports
tests/test_jaal.py      38 tests
```

**Stack:** Python · NetworkX · Streamlit · PyVis · ReportLab · pytest.
Built from scratch for this hackathon. No pre-existing project was used.
