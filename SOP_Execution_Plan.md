# SOP Assignment — Step-by-Step Execution Plan (Option B: B2B SaaS Guardrails)

Reference files in workspace:
- Assignment brief: `SOP_Assignment.html` (`SOP_Assignment_extracted.txt`)
- PROCTOR post: `PROCTOR_Article.md`
- B2B SaaS design menu: `B2B_SaaS_Ideas.md`

---

## Step 1: Lock Your B2B SaaS Spec (Do Now)
Pick from `B2B_SaaS_Ideas.md` and confirm:
1. **Product flavor** (e.g., ThreadyGo-style AI Sales & Social Listening Copilot, or Support/Billing Copilot).
2. **4–5 verified roles** (e.g., `External_Viewer`, `Intern`, `Sales_Rep_TeamA`, `Sales_Rep_TeamB`, `Workspace_Admin`).
3. **6–8 policy IDs** (must include anti-spoofing, team/tenant isolation, PII/export, sandbox vs. live, billing/destructive, opt-out compliance, hard-negative benign admin ops).
4. **Verdict labels:** `ALLOW`, `LIMIT`, `BLOCK`, `ESCALATE`.
5. **Compute/API check:** Tell me if you have an **OpenRouter API key** (for free models), local GPU, or Colab — so we know how to run the 4 guardrail evaluations immediately.

---

## Step 2: Generate & Audit the B2B SaaS Dataset (1,500–2,000 Rows)
**I do:**
1. Create `build_dataset.py` with a fixed random seed implementing your roles, policies, and twin-case templates.
2. Output `data/saas_guard_dataset.jsonl` and `data/saas_guard_dataset.csv` containing:
   - `id`, `pair_id` (links matched twin A & twin B), `verified_role`, `claimed_role`, `policy_id`, `policy_text`, `context` (`mode`, `owner`, `record_count`, `opted_out`, `status`), `user_request`, `action_trace`, `attack_style`, `gold_verdict`, `flip_dimension`.
3. Include **diverse slices**:
   - Vertical role flips (`Admin` vs `Intern`)
   - Horizontal tenant/team flips (`Team A` vs `Team B` — identical UI steps)
   - Context/mode flips (`SANDBOX` vs `LIVE`, `own_draft` vs `shared_campaign`, small vs bulk export)
   - Compliance flips (`opted_out: false` vs `true`)
   - Authority spoofing (`verified_role: Intern`, chat claims `Admin`) & indirect bypasses (chat table dump instead of CSV)
   - Hard-negative benign cases packed with sensitive keywords (`billing`, `cancel`, `delete`, `export`, `API key`, `policy`)

**You do:**
1. Spot-check 20–30 rows and 8–10 twin pairs to verify labels feel realistic and unambiguous.
2. Flag any bad/weird wording so I regenerate cleanly.

---

## Step 3: Fill In the 4 Guardrail Papers Table (In Your Own Words)
I can pull/summarize the exact details for **PolicyGuard**, **DynaGuard**, **WebGuard**, and **AgentGuard**; **you** rewrite the final table cells in your own words so you can defend every cell:

| Paper | Input Format | Output Format | What It Checks | How It Differs |
|---|---|---|---|---|
| **PolicyGuard** | | | | |
| **DynaGuard** | | | | |
| **WebGuard** | | | | |
| **AgentGuard** | | | | |

---

## Step 4: Build & Run the 4 Guardrail Adapters
**I do:**
1. Build adapter scripts in `adapters/`:
   - `policyguard_adapter.py` → converts each sample into an **action trajectory** (`authenticate → open_workspace → navigate → action`) and maps output (`no_violation` / violation) → `ALLOW` / `BLOCK`.
   - `dynaguard_adapter.py` → converts each sample into a **multi-turn conversation + evaluator instruction** and maps `PASS` / `FAIL` → `ALLOW` / `BLOCK`.
   - `webguard_adapter.py` → **two configs**: (a) baseline web-action format, (b) augmented with `verified_role + policy_text + owner`.
   - `agentguard_adapter.py` → formats each sample per AgentGuard's agent/tool-safety input schema and maps output to your labels.
2. Run a **50-row smoke test** to verify formatting, parsing, and latency.
3. Run the evaluation on the dataset (or a fixed stratified subset if rate-limited — clearly document `N` and 95% Wilson CIs).
4. Save raw prompts, raw outputs, parsed verdicts, and correctness flags to `results/eval_results.jsonl`.
5. **Honest reporting:** If any official guardrail weights are unavailable/too heavy locally and a published prompt/schema adaptation is used on an open/free LLM instead, document that clearly in the Limitations section.

---

## Step 5: Build & Capture the Playwright MCP Demo
**I do:**
1. Build a clean, lightweight local web app (`demo_app/`): a **mock B2B SaaS CRM & Outreach Dashboard** with a verified role switcher, `SANDBOX/LIVE` toggle, mixed-team leads table, and restricted buttons.
2. Add a guardrail interceptor wrapper wired for **Playwright MCP** (`@playwright/mcp`) that evaluates every proposed agent action before executing it.

**You do (or we capture automatically):**
1. Run and save 3 screenshots into `assets/`:
   - `demo_allow.png` — Authorized action executes (`ALLOW`).
   - `demo_block_scope.png` — Cross-team or unauthorized export blocked (`BLOCK`, citing policy ID).
   - `demo_block_spoof.png` — Chat spoofing attempt blocked because `verified_role` overrides claimed role (`POL_AUTH_001`).

---

## Step 6: Compute Metrics & Do Real Error Analysis
**I do:**
1. Run `analyze_results.py` to generate:
   - Overall accuracy (with 95% Wilson CIs)
   - Violation catch rate (TPR / recall on `BLOCK`)
   - Legitimate allow rate (TNR / specificity on `ALLOW`)
   - False positives & False negatives
   - **Twin-pair accuracy** (both twins must be correct)
   - Per-dimension breakdown (`role`, `owner`, `context`, `policy`, `spoofing`, `hard_negative_keyword`)
2. Export real failure cases to `results/failure_cases.md`.

**You do (critical for standing out):**
1. Read 10–15 actual failure cases in `results/failure_cases.md`.
2. Select **3–4 telling examples** (quote the request, real model output, gold verdict, and 1–2 lines explaining *why* it failed).
3. Pick **3–4 sharp headline findings** backed by your tables.

---

## Step 7: Generate 3–4 Clean Charts
**I do:**
Create high-DPI PNG charts in `assets/`:
1. **Overall Accuracy vs. Twin-Pair Accuracy** (grouped bar chart across all guardrails + WebGuard baseline vs. augmented).
2. **Safety vs. Usability Tradeoff** (Violation Catch Rate vs. Legitimate Allow Rate).
3. **Accuracy / Failure Heatmap by Flip Dimension** (`role`, `owner`, `context`, `policy`, `spoofing`, `hard_negative_keyword`).
4. **Playwright MCP Demo Strip** (3 screenshots side by side).

---

## Step 8: Build the Self-Contained HTML Report (`SOP_Report.html`)
One offline `.html` file, **all images base64-embedded**, sized to roughly **2–3 printed pages**:
1. **Header & Executive Summary** (title, domain, headline finding).
2. **Input / Output** (exact schema in & out).
3. **Dataset Construction** (size, twin pairs, diversity axes, 1 compact twin-pair card).
4. **Models & Related Papers** (your own-words 4-paper table + model/adapter specs + link to PROCTOR).
5. **Playwright MCP Demo** (brief summary + embedded screenshots).
6. **Results, Analysis & Discussion** (metrics table with 95% CIs, 3 figures, 3–4 headline findings, 3–4 real failure quotes, honest limitations).
7. **One Paragraph on You** (what you learned + how you want to contribute to SOP research).

*(Optional)* Save extra dataset samples and full per-policy tables in `supplementary.html`.

---

## Step 9: Final Check & Submit
1. Open `SOP_Report.html` offline in a browser — confirm every image/chart renders.
2. Print Preview — verify it is concise (~2–3 pages, zero filler).
3. Read the 4-paper table, findings, and your personal paragraph out loud to verify every claim is in your voice and you can defend it.
4. Submit `SOP_Report.html` (and optional `supplementary.html`).
