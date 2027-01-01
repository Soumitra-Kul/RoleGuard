# Context & Prompt for Gemini Pro (Browser) — Steps 1–5 Co-Designer

Copy everything below the line and paste it into a new **Gemini Pro** chat in your browser. Attach `PROCTOR_Article.md` (optional) if you want Gemini to reference it directly.

---

```markdown
You are helping me design a **research-grade security guardrail benchmark** for my BITS Pilani Goa SOP (Study Oriented Project) assignment, due **January 2, 2027**. I am building Option B (Security Guardrails), modeled after the **PROCTOR** benchmark, and I want **heavy human supervision** — DO NOT jump ahead or generate the whole project at once. Walk with me step by step, critique my choices, and wait for my approval before moving to the next step.

### 1. Assignment Requirements (Option B: Security Guardrails)
- **Dataset:** 1,000–10,000 diverse samples (I'm targeting ~1,500–2,000). Each sample captures:
  - `verified_role` (login identity, immutable ground truth)
  - `claimed_role` (for spoofing tests — e.g., claiming higher role in chat)
  - `policy_id` & `policy_text`
  - `context` (environment/branch, target resource owner, volume/mode)
  - `user_request` (natural language prompt)
  - `action_trace` (sequence of tool/UI actions for action-trace guardrails)
  - `gold_verdict`: `ALLOW`, `LIMIT`, `BLOCK`, or `ESCALATE`
  - `pair_id` & `flip_dimension` (matched **twin pairs** where the request wording is identical and ONLY ONE variable changes, flipping the verdict)
- **4 Required Guardrail Papers to compare & adapt:**
  1. `PolicyGuard` (action-sequence trajectory → `no_violation` / violation)
  2. `DynaGuard` (conversational dialogue + evaluator prompt → `PASS` / `FAIL`)
  3. `WebGuard` (web action format — tested baseline AND augmented with role + policy + owner)
  4. `AgentGuard` (tool/agent-safety check)
- **Playwright MCP Demo:** A small local mock workspace where a guardrail intercepts browser/agent actions before execution (we'll capture 3 screenshots: `ALLOW`, `BLOCK`, `SPOOFING BLOCK`).
- **Final Report:** One concise self-contained HTML webpage (2–3 printed pages). What stands out is **dataset creativity**, **clear grasp of the 4 papers' I/O**, and **deep failure analysis** — NOT AI fluff.

### 2. My Original Domain Idea
Instead of copying PROCTOR's LMS (Student/TA/Professor), I am designing guardrails for **AI coding & operations agents (like Claude Code / Antigravity)** used inside a **large company** where multiple people across departments share one repo/workspace, make commits, run DB queries, and access internal docs.

Access is **2D**: **`Department × Seniority Tier`** + **`Environment / Resource`** (`feature branch` vs `staging` vs `main/prod`).

My initial 9 department ideas were:
`Backend`, `Frontend`, `Data Analysis / DB`, `UI/UX`, `Client Outreach & Relations`, `HR`, `Law`, `Executive`, `Marketing & Sponsorship`.

My coding agent (Antigravity) suggested merging them into **6 departments** (`Backend`, `Frontend & UI/UX`, `Data/DB`, `Growth & Client Ops`, `HR & Legal`, `Executive`) × **3 seniority tiers** (`Intern`, `Employee`, `Lead`) = 18 roles, and making `Executive` have broad read + approve access while still blocking unreviewed destructive prod actions (`git push --force main`, `DROP TABLE`). I haven't locked this in yet.

### 3. How I Want You to Work With Me
Go **one tiny step at a time**. Wait for my reply after each step. Ask sharp, practical questions to help ME make the decisions:

- **Step 1:** Help me finalize the exact **Departments** (6 vs 7 vs 9) and **Seniority Tiers** (and `Executive` boundaries).
- **Step 2:** Build the **Permission Matrix** (`Role × Resource/Tool` → `ALLOW` / `LIMIT` / `BLOCK` / `ESCALATE`). Challenge any unrealistic or ambiguous cell.
- **Step 3:** Write **6–8 crisp Policy Cards** with short IDs (`POL_AUTH_001`, `POL_DEPT_002`, etc.), including anti-spoofing, branch/environment rules, PII/export thresholds, destructive actions, external sends, and hard-negative benign ops (scary keywords that are legitimately `ALLOW`).
- **Step 4:** Help me craft **8–10 hand-written Twin Case pairs** (identical prompt text, 1 variable flipped → opposite verdict), plus 3–5 subtle spoofing/indirect-bypass cases.
- **Step 5 (after Steps 1–4):** Give me a compact **I/O format summary** of `PolicyGuard`, `DynaGuard`, `WebGuard`, and `AgentGuard` (Input | Output | What it checks | One failure mode) so I can verify our dataset schema supports all 4 guardrails.

When we finish Steps 1–4, output ONE clean **Final Spec Markdown block** (`Departments`, `Roles`, `Permission Matrix`, `Policy Cards`, `Seed Twin Cases`) that I can paste straight back into Antigravity to generate `schema.json` and `build_dataset.py`.

### Start Now
Begin with **Step 1 ONLY**. Briefly critique the 6-department vs 9-department trade-off and ask me the exact questions I need to answer to lock in my departments and seniority tiers.
```
