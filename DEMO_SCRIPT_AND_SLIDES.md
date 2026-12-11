# Demo Script & Slide Deck Outline — Code Red 2026 (Unisys PS 03)

> **Reminder for the presenter:** Always state clearly that the supplier network and benchmark curves shown here use **synthetic demo data** designed to test the method under controlled conditions.

---

## Part 1: 5–7 Minute Live Demo Script (9 Steps from Section 12.1)

Keep the browser open at **Light mode** (`http://localhost:8080/` or your deployed URL), starting at the default **15 years** slider setting.

### Step 1 — Real stakes & long record lifetimes (~40 sec)
- **What to show:** Point to the top header (**"Partner Quantum Risk Map"**, **"Synthetic demo data"** badge) and the **3-tier Supplier network** map + **Top 5 things to do**.
- **What to say:**
  > "Imagine a pharmaceutical manufacturer whose clinical trial and batch quality records must stay trustworthy for 10 to 30 years. We cannot open our suppliers' internal systems, so we map our 3-tier partner network from incomplete outside signals and rank where quantum exposure hits hardest first."

### Step 2 — Honest uncertainty (~35 sec)
- **What to show:** Point to the **soft, dashed nodes** on the map—specifically **Nimbus Cold Chain Logistics (Tier 1)** and **Ironleaf Solvents (Tier 3)**—and the legend below the map.
- **What to say:**
  > "Most risk tools guess a single score and hide missing data. Here, crisp solid circles mean we are fairly sure. Soft, dashed circles like *Nimbus Cold Chain Logistics* or *Ironleaf Solvents* literally say: we do not have enough proof yet—and we show that uncertainty right on the map."

### Step 3 — Explainable, non-expert partner card (~40 sec)
- **What to show:** Click **Axiom LIMS Software** (Tier 2, red 84%) in the map or Top 5 list. Read the **Supplier detail** panel.
- **What to say:**
  > "A procurement or risk lead doesn't need a cryptography PhD. Clicking *Axiom LIMS Software* gives two plain numbers—Risk (84%) and How sure we are (High 72%)—a one-sentence reason, a clear list of *What we still do not know* (like its software bill of materials), and one concrete action: *Require hybrid post-quantum*."

### Step 4 — "Ask next": turning missing data into a to-do list (~40 sec)
- **What to show:** Scroll down slightly to the **Ask next: what evidence to request first** panel (side-by-side with Top 5).
- **What to say:**
  > "Our key differentiator is *Ask next*. Instead of chasing 50 suppliers blindly, we rank which single missing document from which partner reduces ranking uncertainty the most for the lowest effort—like asking *Ironleaf Solvents* or *Nimbus* for a quick questionnaire or device certificate details first."

### Step 5 — Live "Submit partner attestation" (~45 sec)
- **What to show:** Click **Nimbus Cold Chain Logistics** (soft dashed red node). Inside **Supplier detail**, look at **Submit partner attestation (live demo)**, select **PQC-ready** (or **Hybrid PQC in progress**), type `"Signed vendor questionnaire received"`, and click **Apply attestation**.
- **What to say:**
  > "What happens when a partner actually responds? Let's apply a live attestation for *Nimbus Cold Chain Logistics*. Watch what happens: confidence jumps, the dashed uncertain ring on the map snaps crisp and solid, risk drops, and both the **Top 5** and **Ask next** lists update immediately."
  *(Click **Reset** afterwards if you want to restore the starting view.)*

### Step 6 — Quantum timeline slider (~35 sec)
- **What to show:** Drag the **Years until quantum computer arrives** slider from **15 years** down to **8 years (Pessimistic)**, then up to **24 years (Optimistic)**.
- **What to say:**
  > "Nobody knows the exact year a cryptographically relevant quantum computer arrives, so a single prediction is indefensible. Instead, the slider lets a risk lead test Pessimistic, Central, and Optimistic timelines and watch which suppliers cross into high risk."

### Step 7 — Downstream exposure & "If this supplier upgrades" (~45 sec)
- **What to show:** Click **Axiom LIMS Software** (or **Cobalt Identity Services**) on the map to highlight its outgoing arrows. In **Supplier detail**, scroll to **If this supplier lags, these are affected** and **If this supplier upgrades, who is affected**.
- **What to say:**
  > "Because the network is directed, clicking *Axiom LIMS Software* shows every Tier-1 partner downstream that relies on it—*Veloran API Labs*, *Bluecrest Sterile Fill*, and *Harbor Clinical Data Services*. And below that, *If this supplier upgrades* warns which counterparties are **Compatible**, which **Needs change**, and which are **Unknown**—recommending hybrid/dual-stack mode so upgrades don't break live operations."

### Step 8 — Assumptions & sensitivity lab (~35 sec)
- **What to show:** Scroll to **Assumptions & sensitivity lab**. Move one slider (e.g., **Stress-test band** or **Confidence weight**) and point to **Top-5 stability check** (`Stable` vs `Fragile`).
- **What to say:**
  > "Every weight in our model is exposed and editable—never a black box. Under a ±30% stress test, we openly show which Top-5 suppliers are **Stable** and which ones are **Fragile** near the cutoff—telling judges and risk leads exactly how far to trust our ranking."

### Step 9 — Closing benchmark chart (~40 sec)
- **What to show:** Scroll to **Does it actually rank better?**, pointing to the **Ranking accuracy vs. evidence coverage** chart and the **World mismatch** table.
- **What to say:**
  > "Finally, we test our scorer on synthetic worlds built with a different generative process—where public scans decouple and some partners over-claim. Even at just 40% evidence coverage, our method holds 62.5%–65.1% recall while naive scan flags fall to 24.6%. It's not magic—65% recall still misses partners—which is exactly why *Ask next* exists. Thank you!"

---

## Part 2: Copy-Paste Slide Outline (for Gamma or Canva)

Paste this outline into Gamma ("Paste in text") or build 10 clean slides in Canva:

- **Slide 1 — Title:** *Seeing the Unseen Quantum Risk in Your Partner Network* | Post-quantum readiness for suppliers who won't open their systems (Code Red 2026 · Unisys PS 03 · Synthetic-data prototype)
- **Slide 2 — The Problem:** Long-lived records (10–30 years: clinical records, signed bills of lading, certificates of origin) face "harvest now, decrypt later" and future signature forgery—but enterprises cannot run internal scanners inside third-party suppliers.
- **Slide 3 — Why Naive Tools Fail:** (1) Public TLS scans are a weak proxy for internal signing & PKI; (2) Single quantum arrival dates are guesswork; (3) Dashboards hide missing data instead of flagging uncertainty.
- **Slide 4 — Our Pipeline:** `Evidence (scans, questionnaires, attestations, contracts)` → `Readiness Probabilities (Vulnerable / Transitioning / PQC-ready)` → `Timeline Risk (Mosca-style)` → `Ask Next (value of information)` → `Action & Compatibility Check`.
- **Slide 5 — Honest Uncertainty on the Map:** Crisp nodes = high confidence; soft & dashed nodes = low confidence + explicit list of *What we still do not know*.
- **Slide 6 — Downstream & Upgrade Impact:** Directed dependency graph shows who is exposed when a Tier-2/3 supplier lags, and who breaks (`Compatible` / `Needs change` / `Unknown`) if a partner upgrades without hybrid/dual-stack mode.
- **Slide 7 — "Ask Next" (Our Key Differentiator):** Ranks missing evidence by expected uncertainty reduction divided by effort—turning unknown gaps into a concrete outreach to-do list.
- **Slide 8 — Transparency & Stress Testing:** All assumptions (`confidence weight`, `timeline slope`, `τ`) are visible and editable; sensitivity testing flags **Stable** vs. **Fragile** Top-5 suppliers.
- **Slide 9 — Non-Circular Synthetic Benchmark:** Tested under deliberate mismatch (decoupled public scans + over-claiming attestations). At 40% coverage: **Our method 65.1% → 62.5%** vs. **Scan flag 34.4% → 24.6%** (synthetic benchmark).
- **Slide 10 — Live Demo & What's Next:** Recap the 4 judging criteria met (accuracy, uncertainty, prioritisation, non-expert clarity) and next steps (connect real partner questionnaires & NIST FIPS 203/204/205 attestation workflows).

---

## Part 3: Judge Q&A Cheat Sheet (Plain-English Answers from Section 12.3)

1. **"Is this real supplier data?"**
   > "No—it's synthetic by design so we know the true risk state and can measure accuracy honestly. Our live TLS scanner also proves the evidence pipeline works on real public endpoints."
2. **"Isn't your benchmark circular (testing your model on its own rules)?"**
   > "We built the data generator to differ from the scorer: public scans can decouple from internal signing, and self-reported attestations can over-claim. Under matched, moderate, and severe mismatch, recall drops only slightly (65.1% to 62.5%)."
3. **"How did you pick the probabilities and weights?"**
   > "They are transparent, editable assumptions—not learned black-box weights. That's why we built the *Assumptions & sensitivity lab* to show how much the Top-5 changes under a ±30% stress test."
4. **"What about internal PKI and document signing that you can't see from outside?"**
   > "We don't guess them. They are explicitly listed under *What we still do not know*, lower the supplier's confidence score (turning the node dashed), and feed *Ask next*."
5. **"Why not just use a normal crypto inventory tool?"**
   > "Inventory tools assume you have admin access inside the systems you're scanning. Partners won't grant that access—our tool is built specifically for the partner side."
6. **"How do you handle the unknown quantum timeline?"**
   > "Nobody knows the exact year a quantum computer arrives, so we never hardcode one date. The timeline slider lets the user compare Pessimistic, Central, and Optimistic scenarios."
7. **"What is actually new here?"**
   > "Individual risk scoring and Mosca timelines are established. Our contribution is combining **partner-network scope**, **explicit confidence on every node**, **value-of-information ('Ask next')**, and a **non-circular self-testing benchmark**."

---

## Part 4: Pre-Event Checklist (Before 28 Dec 2026)

- [ ] **Check Code Red 2026 rules:** Confirm whether pre-built code, templates, or AI tools are allowed, and ask organizers if they will supply a supplier dataset at the event.
- [ ] **Push `CODE RED` to GitHub:** Sign in with GitHub Desktop (or install Git) so teammates A, B, and C have the updated frontend (`src/lib/api.ts`, `src/lib/risk.ts`, `src/routes/index.tsx`, `src/components/BenchmarkChart.tsx`, and `DEMO_SCRIPT_AND_SLIDES.md`).
- [ ] **Wire teammate B's real benchmark JSON** into `src/components/BenchmarkChart.tsx` once generated, and **wire teammate C's FastAPI URL** via `VITE_API_BASE_URL` if running live.
- [ ] **Record a 5–7 min backup demo video in OBS** around **Hour 20** of the build (in case Wi-Fi or live servers hiccup on stage).
