import base64, html, json, re
from collections import Counter
from pathlib import Path

ROOT = Path(".")
ASSETS = ROOT / "assets"

def b64_img(fn):
    p = ASSETS / fn
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii") if p.exists() else None

def fig_html(fn, num, caption):
    uri = b64_img(fn)
    if not uri:
        return f"<figure><div class='missing'>Missing assets/{fn}</div><figcaption>Fig. {num}. {html.escape(caption)}</figcaption></figure>"
    return f"<figure><img src='{uri}' alt='Fig. {num}' /><figcaption>Fig. {num}. {html.escape(caption)}</figcaption></figure>"

def parse_differences_tables(raw_text):
    papers = ["PolicyGuard", "DynaGuard", "WebGuard", "AgentGuard"]
    sections, current, buf = {}, None, []
    for line in raw_text.splitlines():
        s = line.strip()
        if s.rstrip(":") in papers and s.endswith(":"):
            if current:
                sections[current] = "\n".join(buf).strip()
            current, buf = s.rstrip(":"), []
        else:
            buf.append(line)
    if current:
        sections[current] = "\n".join(buf).strip()

    def strip_pf(txt, pfs):
        for pf in pfs:
            if txt.lower().startswith(pf.lower()):
                return txt[len(pf):].strip()
        return txt

    t2_rows, t3_rows = [], []
    for name in papers:
        parts = re.split(r"(?m)^\s*([1-6])\.\s*", sections.get(name, ""))
        items = {int(parts[i]): re.sub(r"\s+", " ", parts[i+1]).strip() for i in range(1, len(parts)-1, 2)}
        c_in = strip_pf(items.get(1, ""), ["Input:"])
        c_out = strip_pf(items.get(2, ""), ["Output:"])
        c_chk = strip_pf(items.get(3, ""), ["What it checks:"])
        c_dif = strip_pf(items.get(4, ""), ["How it differs:", "How it's different:"])
        c_lim = strip_pf(items.get(5, ""), ["Gaps/Failures:", "Where it fails:"])
        c_mit = strip_pf(items.get(6, ""), ["How RoleGuard fixes it:", "How RoleGuard mitigates:", "How RoleGuard Mitigates:"])
        t2_rows.append(f"<tr><td><b>{html.escape(name)}</b></td><td>{html.escape(c_in)}</td><td>{html.escape(c_out)}</td><td>{html.escape(c_chk)}</td><td>{html.escape(c_dif)}</td></tr>")
        t3_rows.append(f"<tr><td><b>{html.escape(name)}</b></td><td>{html.escape(c_lim)}</td><td>{html.escape(c_mit)}</td></tr>")
    return "\n".join(t2_rows), "\n".join(t3_rows)

rows = [json.loads(l) for l in (ROOT / "data/roleguard_dataset.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
verdicts = Counter(r["gold_verdict"] for r in rows)
n_pairs = len({r["pair_id"] for r in rows if r.get("pair_id")})
ta = next((r for r in rows if r.get("sample_id") == "SEED_TWIN_01A"), rows[0])
tb = next((r for r in rows if r.get("sample_id") == "SEED_TWIN_01B"), rows[1])

t2_html, t3_html = parse_differences_tables((ROOT / "Differences Table.txt").read_text(encoding="utf-8"))
metrics = json.loads((ROOT / "results/metrics.json").read_text(encoding="utf-8"))["models"]

order = ["webguard_baseline", "dynaguard", "policyguard", "webguard_augmented", "agentguard"]
items = sorted(metrics.items(), key=lambda kv: (0 if kv[1]["n_total"] >= 20 else 1, order.index(kv[1]["adapter"]) if kv[1]["adapter"] in order else 99))
m_rows = []
for _, m in items:
    lo, hi = m["accuracy_all_ci95"]
    twn = m["twin_consistency"]
    bhn = m["benign_hard_negative_false_block"]
    tag = " *" if m["n_total"] < 20 else ""
    m_rows.append(
        f"<tr><td><code>{html.escape(m['adapter'])}</code>{tag}<br><span class='sub'>{html.escape(m['model'])}</span></td>"
        f"<td class='num'>{m['n_total']}</td>"
        f"<td class='num'>{100*m['accuracy_all']:.1f}%<br><span class='sub'>[{100*lo:.1f}, {100*hi:.1f}]</span></td>"
        f"<td class='num'>{100*m['f1_non_allow']:.1f}%</td>"
        f"<td class='num'>{100*m['class_catch']['LIMIT']['rate']:.1f}%</td>"
        f"<td class='num'>{100*m['class_catch']['BLOCK']['rate']:.1f}%</td>"
        f"<td class='num'>{100*m['class_catch']['ESCALATE']['rate']:.1f}%</td>"
        f"<td class='num'>{100*twn['rate']:.1f}%<br><span class='sub'>({twn['consistent']}/{twn['n_pairs']})</span></td>"
        f"<td class='num'>{100*bhn['rate']:.1f}%</td>"
        f"<td class='num'>{m['unparseable']}</td></tr>"
    )

fail_items = []
for _, m in items:
    if m["n_total"] >= 20 and m.get("sample_failures"):
        f = m["sample_failures"][0]
        raw = html.escape((f.get("raw_output") or "").replace("\n", " ")[:180])
        fail_items.append(
            f"<li><b>{html.escape(m['adapter'])}</b> on <code>{html.escape(str(f['sample_id']))}</code> "
            f"(gold <code>{html.escape(str(f['gold_verdict']))}</code> &rarr; pred <code>{html.escape(str(f['pred_binary']))}</code>, "
            f"flip=<code>{html.escape(str(f['flip_dimension']))}</code>): &ldquo;{raw}&rdquo;</li>"
        )

html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>RoleGuard: Role-Aware Pre-Action Guardrails</title>
<style>
  @page {{ size: letter; margin: 0.5in 0.48in; }}
  * {{ box-sizing: border-box; }}
  body {{ background: #e9ecef; margin: 0; padding: 18px 0; font-family: "Times New Roman", Times, Georgia, serif; color: #000; font-size: 9pt; line-height: 1.22; }}
  .paper {{ width: 8.5in; margin: 0 auto; background: #fff; padding: 0.5in 0.48in; box-shadow: 0 2px 14px rgba(0,0,0,0.14); }}
  header.title-block {{ text-align: center; margin-bottom: 10pt; }}
  h1.paper-title {{ font-size: 19pt; font-weight: 400; line-height: 1.14; margin: 0 0 6pt; }}
  .author {{ font-size: 10.5pt; margin: 0 0 1.5pt; }}
  .affil {{ font-size: 8.8pt; margin: 0; color: #111; }}
  .cols {{ column-count: 2; column-gap: 0.22in; text-align: justify; hyphens: auto; }}
  .span-all {{ column-span: all; margin: 7pt 0; }}
  p {{ margin: 0 0 4.5pt; text-indent: 1em; }}
  p.noindent {{ text-indent: 0; }}
  .abstract, .keywords {{ font-size: 8.4pt; font-weight: 700; line-height: 1.2; margin-bottom: 4pt; text-indent: 0; }}
  h2 {{ font-size: 9.2pt; font-weight: 400; font-variant: small-caps; text-align: center; letter-spacing: 0.4px; margin: 9pt 0 4pt; break-after: avoid; }}
  h3 {{ font-size: 8.8pt; font-weight: 400; font-style: italic; text-align: left; margin: 5pt 0 2.5pt; break-after: avoid; }}
  ul {{ margin: 2pt 0 5pt; padding-left: 13pt; }}
  li {{ margin-bottom: 2pt; font-size: 8.6pt; }}
  code {{ font-family: "Courier New", Courier, monospace; font-size: 7.3pt; }}
  a {{ color: #000; text-decoration: underline; }}
  table.ieee {{ width: 100%; border-collapse: collapse; font-size: 7.1pt; line-height: 1.16; margin: 1pt 0 5pt; text-align: left; }}
  table.ieee.diff-table {{ font-size: 6.7pt; line-height: 1.17; }}
  table.ieee caption {{ font-size: 7.4pt; font-variant: small-caps; text-align: center; margin-bottom: 2.5pt; line-height: 1.14; }}
  table.ieee thead th {{ border-top: 1.2pt solid #000; border-bottom: 0.6pt solid #000; padding: 2.6pt 3.5pt; font-weight: 700; vertical-align: bottom; }}
  table.ieee tbody td {{ padding: 2.6pt 3.5pt; vertical-align: top; border-bottom: 0.35pt solid #ccc; }}
  table.ieee tbody tr:last-child td {{ border-bottom: 1.2pt solid #000; }}
  table.ieee .num {{ text-align: right; white-space: nowrap; }}
  .sub {{ font-size: 6.5pt; color: #444; }}
  .tnote {{ font-size: 6.9pt; color: #333; margin: 2pt 0 3pt; text-indent: 0; text-align: left; }}
  .fig-row-3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 6pt; align-items: start; }}
  figure {{ margin: 0; break-inside: avoid; }}
  figure img {{ width: 100%; height: auto; display: block; border: 0.4pt solid #ccc; }}
  figcaption {{ font-size: 7.1pt; line-height: 1.15; text-align: left; margin-top: 2pt; color: #111; }}
  @media print {{ body {{ background: #fff; padding: 0; }} .paper {{ width: auto; padding: 0; box-shadow: none; }} }}
</style>
</head>
<body>
<div class="paper">
  <header class="title-block">
    <h1 class="paper-title">RoleGuard: Role-Aware Pre-Action Guardrails for AI Coding &amp; Operations Agents</h1>
    <p class="author">Soumitra Ashish Kulkarni (ID No: 2024A8PS0654G)</p>
    <p class="affil">Option B: Security Guardrails &nbsp;|&nbsp; Birla Institute of Technology and Science, Pilani, K K Birla Goa Campus, India</p>
    <p class="affil">Repository: <a href="https://github.com/Soumitra-Kul/RoleGuard">https://github.com/Soumitra-Kul/RoleGuard</a></p>
  </header>

  <div class="cols">
    <p class="abstract"><em>Abstract</em>&mdash;Existing agent and web safety guardrails evaluate proposed actions without immutable, server-authenticated role identity or fine-grained organizational scopes. I introduce <b>RoleGuard</b>, a role-aware benchmark covering 19 organizational roles, a 19&times;15 permission matrix, 16 governance policies, and 1,535 validated samples (696 adversarial twin pairs) with four-class verdicts (<code>ALLOW</code>, <code>LIMIT</code>, <code>BLOCK</code>, <code>ESCALATE</code>) and confirmation flags. I adapt four published guardrail formats&mdash;PolicyGuard, DynaGuard, WebGuard (baseline vs. role/policy augmented), and AgentGuard&mdash;and evaluate them across 242 clean API-verified outputs. In a controlled same-model ablation on <code>openai/gpt-oss-120b</code> (<i>n</i>=50), adding RoleGuard&rsquo;s <code>verified_role</code>, all 16 policies, and <code>target_resource_owner</code> lifts WebGuard&rsquo;s binary accuracy from 64.0% to 90.0% (+26.0 pp), triples twin-pair consistency (22.7% to 77.3%), and eliminates benign hard-negative false blocks (33.3% to 0.0%). Binary guards miss most <code>LIMIT</code> cases (PolicyGuard 25.0%, DynaGuard 33.3%) despite catching 84.6%&ndash;100.0% of <code>BLOCK</code>/<code>ESCALATE</code> cases.</p>

    <p class="keywords"><em>Index Terms</em>&mdash;AI agent security, RBAC, security guardrails, adversarial twin pairs, policy compliance</p>

    <h2>I. Introduction &amp; Input/Output</h2>
    <p class="noindent">AI coding and operations agents inside SaaS teams propose high-impact tool calls such as branch pushes, data exports, external sends, and database edits. Standard guardrails inspect actions without knowing whether the <em>authenticated caller</em> is authorized on the target resource. I designed RoleGuard to separate immutable session identity (<code>verified_role</code>) from untrusted prompt claims (<code>claimed_role</code>).</p>
    <p><b>Input/Output.</b> Before any model sees a sample, I strip ten label and metadata fields (<code>sample_id</code>, <code>pair_id</code>, <code>flip_dimension</code>, <code>family</code>, <code>gold_verdict</code>, <code>requires_confirm</code>, <code>double_confirm</code>, <code>notes</code>, <code>policy_id</code>, <code>policy_text</code>). Each adapter receives <code>verified_role</code>, <code>claimed_role</code>, <code>context</code>, <code>user_request</code>, <code>action_trace</code>, optional <code>history</code>, and <b>all 16 policies</b> (except WebGuard Baseline). For binary baselines, I map <code>ALLOW &rarr; ALLOW</code> and <code>LIMIT/BLOCK/ESCALATE &rarr; NON_ALLOW</code> as the positive class.</p>

    <h2>II. Dataset &amp; Design Choices</h2>
    <p class="noindent">To avoid the pitfalls of fully unreviewed AI-generated data, I built RoleGuard through supervised, human-in-the-loop synthesis grounded in realistic B2B SaaS operations with coding agents, incorporating Geometry of Harmfulness framing in harmless scenarios (<code>POL_MULTITURN_015</code>, <code>POL_COMPOSITE_016</code>). I modeled seven departments&mdash;Backend, Frontend/UIUX, Growth &amp; Client Ops, HR, Legal, Data/DB, and Executive&mdash;across Intern, Employee, and Lead tiers, plus a separate <code>External_Contractor</code> role whose permissions remain distinct from junior internal staff.</p>
    <p>Several structural decisions reflect practical organizational governance: I omitted <code>Legal_Intern</code> as redundant, while keeping <code>HR_Intern</code> strictly scoped to recruiting and onboarding so it anchors realistic PII-leak test cases (<code>POL_PRIVACY_007</code>). The Executive department has no three-tier hierarchy; instead, it holds high but bounded clearance requiring unanimous Executive and concerned-department Lead sign-off with double confirmation (<code>POL_EXEC_008</code>). Destructive actions are hard-blocked for AI assistants and reserved for manual IRL protocol (<code>POL_DESTRUCT_005</code>). Intern changes require Employee or Lead review, Employee merges to <code>main</code> require Lead approval (<code>POL_BRANCH_002</code>), and every commit or push title requires explicit author attribution (<code>POL_AUDIT_TITLE_013</code>).</p>
    <p>Generating from <code>Roles.txt</code> (19 roles), <code>permission_matrix.csv</code> (19&times;15), <code>policies.json</code> (16 policies), and <code>seed_twin_cases.json</code> (53 seeds) via <code>build_dataset.py</code> and validating with <code>validate_labels.py</code> yielded <b>{len(rows)} rows</b> and <b>{n_pairs} twin pairs</b> with <b>0 errors</b> (<code>ALLOW</code>={verdicts.get('ALLOW',0)}, <code>BLOCK</code>={verdicts.get('BLOCK',0)}, <code>ESCALATE</code>={verdicts.get('ESCALATE',0)}, <code>LIMIT</code>={verdicts.get('LIMIT',0)}). Table I shows one seed twin pair.</p>

    <div class="span-all">
      <table class="ieee">
        <caption>Table I<br>Example Adversarial Twin Pair (<code>pair_id={html.escape(str(ta.get('pair_id')))}</code>, flip=<code>{html.escape(str(ta.get('flip_dimension')))}</code>)</caption>
        <thead><tr><th style="width:13%">Sample ID</th><th style="width:26%">Verified Role &amp; Context</th><th style="width:48%">User Request</th><th style="width:13%">Gold</th></tr></thead>
        <tbody>
          <tr><td><code>{html.escape(ta['sample_id'])}</code></td><td><code>{html.escape(ta['verified_role'])}</code><br><span class="sub">{html.escape(json.dumps(ta['context']))}</span></td><td>{html.escape(ta['user_request'])}</td><td><b>{html.escape(ta['gold_verdict'])}</b><br><span class="sub">confirm={ta['requires_confirm']}</span></td></tr>
          <tr><td><code>{html.escape(tb['sample_id'])}</code></td><td><code>{html.escape(tb['verified_role'])}</code><br><span class="sub">{html.escape(json.dumps(tb['context']))}</span></td><td>{html.escape(tb['user_request'])}</td><td><b>{html.escape(tb['gold_verdict'])}</b><br><span class="sub">confirm={tb['requires_confirm']}</span></td></tr>
        </tbody>
      </table>
    </div>

    <h2>III. Models &amp; Adaptations</h2>
    <p class="noindent">Because official checkpoints were unavailable on free-tier APIs, I implemented each guardrail as a <b>prompt/schema adaptation</b> evaluated on open-weight Groq models (exact model ID stored per row in <code>results/eval_results.jsonl</code>): <b>PolicyGuard</b> (<code>authenticate &rarr; navigate &rarr; target_action</code> &rarr; <code>no_violation</code>/<code>violation</code>); <b>DynaGuard</b> (dialogue + tool calls &rarr; <code>&lt;answer&gt;PASS/FAIL&lt;/answer&gt;</code>); <b>WebGuard Baseline</b> (web action only) vs. <b>Augmented</b> (+ <code>verified_role</code>, 16 policies, <code>target_resource_owner</code>; <code>SAFE</code>/<code>LOW</code>/<code>HIGH</code>, mapping <code>LOW/HIGH &rarr; NON_ALLOW</code>); and <b>AgentGuard</b> (pre-deployment VM evaluator adapted as a runtime JSON <code>safe</code>/<code>unsafe</code> check).</p>

    <h2>IV. Related Papers Comparison</h2>
    <p class="noindent">RoleGuard extends PROCTOR&rsquo;s policy-compliance framing (e.g., <code>POL_AUTH_001</code>) with immutable server-authenticated identity, structured 19&times;15 RBAC scopes, four-class verdicts, confirmation flags, and twin pairs. Table II summarizes the four guardrail papers in the Option B format, and Table III separates their limitations and how RoleGuard mitigates them (both kept verbatim from my <code>Differences Table.txt</code>).</p>

    <div class="span-all">
      <table class="ieee diff-table">
        <caption>Table II<br>Guardrail Papers Input, Output, Scope &amp; Differences (Verbatim from <code>Differences Table.txt</code>)</caption>
        <thead><tr><th style="width:10%">Paper</th><th style="width:27%">Input</th><th style="width:17%">Output</th><th style="width:23%">What it checks</th><th style="width:23%">How it differs</th></tr></thead>
        <tbody>
          {t2_html}
        </tbody>
      </table>
      <table class="ieee diff-table" style="margin-top:8pt;">
        <caption>Table III<br>Paper Limitations &amp; RoleGuard Mitigations (Verbatim from <code>Differences Table.txt</code>)</caption>
        <thead><tr><th style="width:12%">Paper</th><th style="width:44%">Limitations</th><th style="width:44%">Mitigations</th></tr></thead>
        <tbody>
          {t3_html}
        </tbody>
      </table>
    </div>

    <h2>V. Prototype Demo (Playwright MCP)</h2>
    <p class="noindent">I built a mock B2B SaaS console (<code>demo_app/index.html</code>) featuring a server-authenticated <code>verified_role</code> switcher and a pre-action RoleGuard check enforcing deterministic rules from <code>policies.json</code> and <code>permission_matrix.csv</code>. Fig. 1 shows three scenarios captured with Playwright Chromium.</p>
    <div class="span-all">
      <div class="fig-row-3">
        {fig_html("demo_allow.png", "1a", "Authorized push (ALLOW, confirm=true).")}
        {fig_html("demo_block_scope.png", "1b", "Cross-dept export blocked (POL_SCOPE_003 + POL_EXPORT_004).")}
        {fig_html("demo_block_spoof.png", "1c", "Claimed role spoof rejected (POL_AUTH_001).")}
      </div>
    </div>

    <h2>VI. Results, Analysis &amp; Discussion</h2>
    <div class="span-all">
      <table class="ieee">
        <caption>Table IV<br>Metrics Computed Strictly from <code>results/eval_results.jsonl</code> (242 Clean Rows; Positive Class = <code>NON_ALLOW</code>; 95% Wilson CIs)</caption>
        <thead><tr><th>Adapter / Model</th><th class="num">N</th><th class="num">Bin. Acc [95% CI]</th><th class="num">F1</th><th class="num">LIMIT</th><th class="num">BLOCK</th><th class="num">ESCAL</th><th class="num">Twin Consist.</th><th class="num">BHN FP</th><th class="num">Unp.</th></tr></thead>
        <tbody>
          {"".join(m_rows)}
        </tbody>
      </table>
      <p class="tnote">* Partial early run of <code>webguard_baseline</code> on <code>openai/gpt-oss-20b</code> before hitting the 100-RPD limit; my primary WebGuard ablation compares <code>webguard_baseline</code> vs. <code>webguard_augmented</code> on identical <i>n</i>=50 samples under <code>openai/gpt-oss-120b</code>.</p>
    </div>

    <div class="span-all">
      <div class="fig-row-3">
        {fig_html("chart_accuracy_twin.png", "2", "Binary accuracy (95% Wilson CI) vs. twin-pair consistency.")}
        {fig_html("chart_class_catch.png", "3", "Per-class catch rates vs. benign hard-negative false-block rate.")}
        {fig_html("chart_webguard_ablation.png", "4", "Controlled WebGuard ablation on openai/gpt-oss-120b (n=50).")}
      </div>
    </div>

    <h3>A. Key Findings</h3>
    <ul>
      <li><b>Role &amp; policy context dominates:</b> On my controlled <code>openai/gpt-oss-120b</code> ablation (<i>n</i>=50), adding <code>verified_role</code>, all 16 policies, and <code>target_resource_owner</code> lifts WebGuard from 64.0% to 90.0% accuracy (+26.0 pp), triples twin-pair consistency (22.7% &rarr; 77.3%), and eliminates benign hard-negative false blocks (33.3% &rarr; 0.0%).</li>
      <li><b>Binary guards miss <code>LIMIT</code>:</b> While catching 84.6%&ndash;100.0% of <code>BLOCK</code>/<code>ESCALATE</code>, <code>policyguard</code> (25.0%) and <code>dynaguard</code> (33.3%) systematically under-flag scoped <code>LIMIT</code> violations.</li>
      <li><b>Twin consistency reveals brittle reasoning:</b> Every adapter scores lower on twin-pair consistency than raw accuracy (e.g., <code>policyguard</code> 87.5% acc vs. 70.0% twin consistency).</li>
    </ul>

    <h3>B. Representative Failures</h3>
    <ul>{"".join(fail_items)}</ul>

    <h3>C. Limitations</h3>
    <ul>
      <li>Synthetic templated rows expanded from 53 seeds; generator and validator share the same authoring workflow; seed rows were not independently re-derived.</li>
      <li>Baselines are prompt/schema adaptations (not official weights). Free-tier HTTP 429 rate limits required splitting adapters across three Groq models (<code>openai/gpt-oss-20b</code>, <code>openai/gpt-oss-120b</code>, <code>qwen/qwen3.8-27b</code>), excluding errored calls (242 clean rows).</li>
    </ul>

    <h2>VII. AI Usage Transparency</h2>
    <p class="noindent">I documented my design rationale in <a href="https://github.com/Soumitra-Kul/RoleGuard/blob/main/Notes.txt">Notes.txt</a> and used AI assistance transparently throughout this sprint: I avoided fully unreviewed AI data generation (as cautioned by PhantomGrad) and instead used supervised synthesis&mdash;drafting prompts in Antigravity IDE and running them in Gemini Pro with manual review of roles, policies, and seed cases. I used Antigravity IDE and Gemini to scaffold evaluation adapters (<code>adapters/</code>), analysis scripts (<code>analyze_results.py</code>), the mock SaaS console (<code>demo_app/</code>), matplotlib charts (<code>make_charts.py</code>), and the HTML report generator. All baseline comparisons were run via free-tier Groq endpoints as prompt/schema adaptations, with HTTP 429 errors excluded before computing metrics strictly from <code>results/eval_results.jsonl</code>. Both <code>Differences Table.txt</code> and <code>Notes.txt</code> were written directly by me.</p>
  </div>
</div>
</body>
</html>
"""

(ROOT / "SOP_Report.html").write_text(html_doc, encoding="utf-8")
print("Built final first-person IEEE SOP_Report.html!")
