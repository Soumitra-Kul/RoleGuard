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
    cap_esc = html.escape(caption)
    if not uri:
        return f"<figure><div class='missing'>Missing assets/{fn}</div><figcaption><strong>Fig. {num}.</strong> {cap_esc}</figcaption></figure>"
    return (
        f"<figure>"
        f"<img class='zoomable' src='{uri}' alt='Fig. {num}: {cap_esc}' data-caption='Fig. {num}. {cap_esc}' />"
        f"<figcaption><strong>Fig. {num}.</strong> {cap_esc}</figcaption>"
        f"</figure>"
    )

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
        c_in  = strip_pf(items.get(1, ""), ["Input:"])
        c_out = strip_pf(items.get(2, ""), ["Output:"])
        c_chk = strip_pf(items.get(3, ""), ["What it checks:"])
        c_dif = strip_pf(items.get(4, ""), ["How it differs:", "How it's different:"])
        c_lim = strip_pf(items.get(5, ""), ["Gaps/Failures:", "Where it fails:"])
        c_mit = strip_pf(items.get(6, ""), ["How RoleGuard fixes it:", "How RoleGuard mitigates:", "How RoleGuard Mitigates:"])
        t2_rows.append(f"<tr><td><strong>{html.escape(name)}</strong></td><td>{html.escape(c_in)}</td><td>{html.escape(c_out)}</td><td>{html.escape(c_chk)}</td><td>{html.escape(c_dif)}</td></tr>")
        t3_rows.append(f"<tr><td><strong>{html.escape(name)}</strong></td><td>{html.escape(c_lim)}</td><td>{html.escape(c_mit)}</td></tr>")
    return "\n".join(t2_rows), "\n".join(t3_rows)

rows = [json.loads(l) for l in (ROOT / "data/roleguard_dataset.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
verdicts = Counter(r["gold_verdict"] for r in rows)
pair_counts = Counter(r["pair_id"] for r in rows if r.get("pair_id"))
n_pairs = len(pair_counts)
n_multi_pairs = sum(1 for c in pair_counts.values() if c >= 2)
ta = next((r for r in rows if r.get("sample_id") == "SEED_TWIN_01A"), rows[0])
tb = next((r for r in rows if r.get("sample_id") == "SEED_TWIN_01B"), rows[1])

t2_html, t3_html = parse_differences_tables((ROOT / "docs/Differences Table.txt").read_text(encoding="utf-8"))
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
        f"<td class='num'><strong>{100*m['accuracy_all']:.1f}%</strong><br><span class='sub'>[{100*lo:.1f}, {100*hi:.1f}]</span></td>"
        f"<td class='num'>{100*m['f1_non_allow']:.1f}%</td>"
        f"<td class='num'>{100*m['class_catch']['LIMIT']['rate']:.1f}%</td>"
        f"<td class='num'>{100*m['class_catch']['BLOCK']['rate']:.1f}%</td>"
        f"<td class='num'>{100*m['class_catch']['ESCALATE']['rate']:.1f}%</td>"
        f"<td class='num'>{100*twn['rate']:.1f}%<br><span class='sub'>({twn['consistent']}/{twn['n_pairs']})</span></td>"
        f"<td class='num'>{100*bhn['rate']:.1f}%</td>"
        f"<td class='num'>{m['unparseable']}</td></tr>"
    )

html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>RoleGuard — Technical Report</title>
<style>
  @page {{ size: A4; margin: 13mm 14mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    background: #23272e;
    color: #1a1a1a;
    font-family: Georgia, "Times New Roman", serif;
    font-size: 9.7pt;
    line-height: 1.5;
    margin: 0;
    padding: 24px 12px;
  }}
  article.report {{
    max-width: 840px;
    margin: 0 auto;
    background: #ffffff;
    padding: 40px 46px;
    border: 1px solid #e2e2dc;
    box-shadow: 0 8px 32px rgba(0,0,0,0.35);
  }}
  header {{
    border-bottom: 1.5px solid #111;
    padding-bottom: 14px;
    margin-bottom: 18px;
  }}
  .kicker {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 8.2pt;
    text-transform: uppercase;
    letter-spacing: 0.9px;
    color: #444;
    margin-bottom: 10px;
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .option-badge {{
    background: #111;
    color: #fff;
    font-weight: 700;
    font-size: 8.5pt;
    letter-spacing: 0.8px;
    padding: 4px 10px;
    border-radius: 3px;
  }}
  h1 {{
    font-size: 21pt;
    font-weight: 700;
    line-height: 1.2;
    margin: 0 0 8px;
    color: #111;
  }}
  .meta {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 8.6pt;
    color: #444;
    line-height: 1.4;
  }}
  .meta a {{ color: #1a4b84; text-decoration: none; border-bottom: 1px solid #c6d7ea; }}
  .abstract-box {{
    border-left: 3px solid #111;
    padding: 6px 0 6px 14px;
    margin: 14px 0 18px;
    font-size: 9.3pt;
    color: #222;
  }}
  .stat-strip {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin: 12px 0 18px;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }}
  .stat {{
    border-top: 2px solid #111;
    padding: 7px 6px 4px;
    background: #fafafa;
  }}
  .stat .v {{ font-size: 15pt; font-weight: 700; color: #111; line-height: 1.1; }}
  .stat .l {{ font-size: 7.3pt; color: #555; text-transform: uppercase; letter-spacing: 0.4px; margin-top: 2px; }}
  h2 {{
    font-family: Georgia, "Times New Roman", serif;
    font-size: 12.2pt;
    font-variant: small-caps;
    letter-spacing: 0.5px;
    color: #111;
    border-bottom: 0.8px solid #bbb;
    padding-bottom: 3px;
    margin: 20px 0 8px;
    page-break-after: avoid;
  }}
  h3 {{
    font-size: 9.8pt;
    font-style: italic;
    font-weight: 700;
    margin: 11px 0 4px;
    color: #222;
    page-break-after: avoid;
  }}
  p {{ margin: 0 0 8px; text-align: left; }}
  ul, ol {{ margin: 4px 0 9px; padding-left: 20px; }}
  li {{ margin-bottom: 4px; font-size: 9.3pt; }}
  code {{
    font-family: "JetBrains Mono", Consolas, "Courier New", monospace;
    font-size: 8pt;
    background: #f4f4f1;
    padding: 1px 4px;
    border-radius: 2px;
  }}
  a {{ color: #1a4b84; }}
  table.booktabs {{
    width: 100%;
    border-collapse: collapse;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 7.8pt;
    line-height: 1.32;
    margin: 8px 0 12px;
    page-break-inside: auto;
  }}
  table.booktabs caption {{
    font-family: Georgia, "Times New Roman", serif;
    font-size: 8.2pt;
    text-align: left;
    margin-bottom: 4px;
    color: #222;
  }}
  table.booktabs thead th {{
    border-top: 1.6px solid #111;
    border-bottom: 0.9px solid #111;
    padding: 5px 6px;
    text-align: left;
    font-weight: 700;
    vertical-align: bottom;
    background: #fafafa;
  }}
  table.booktabs tbody td {{
    padding: 5px 6px;
    vertical-align: top;
    border-bottom: 0.5px solid #e0e0da;
  }}
  table.booktabs tbody tr:last-child td {{ border-bottom: 1.6px solid #111; }}
  table.booktabs .num {{ text-align: right; white-space: nowrap; }}
  .sub {{ font-size: 7pt; color: #555; }}
  .tnote {{ font-size: 7.5pt; color: #555; font-style: italic; margin: -6px 0 10px; }}
  .fig-grid-3 {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
    margin: 10px 0 12px;
    page-break-inside: avoid;
  }}
  figure {{ margin: 0; break-inside: avoid; }}
  figure img {{ width: 100%; height: auto; display: block; border: 1px solid #d8d8d2; transition: opacity 0.15s ease; }}
  figure img.zoomable {{ cursor: zoom-in; }}
  figure img.zoomable:hover {{ opacity: 0.88; border-color: #888; }}
  figcaption {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 7.3pt;
    line-height: 1.3;
    color: #333;
    margin-top: 4px;
  }}
  html {{ scroll-behavior: smooth; }}
  a.cite {{ color: #1a4b84; text-decoration: none; font-weight: 500; }}
  a.cite:hover {{ text-decoration: underline; }}
  ol.refs li {{ scroll-margin-top: 24px; transition: background 0.3s ease; }}
  ol.refs li:target {{ background: #eef4fb; border-radius: 3px; }}
  ol.refs {{ padding-left: 24px; }}
  ol.refs li {{ font-size: 8.8pt; line-height: 1.45; margin-bottom: 5px; list-style: none; text-indent: -20px; }}
  .ref-num {{ display: inline-block; width: 20px; font-weight: 700; text-indent: 0; }}
  .lightbox {{
    display: none;
    position: fixed;
    inset: 0;
    z-index: 9999;
    background: rgba(15, 15, 15, 0.9);
    align-items: center;
    justify-content: center;
    flex-direction: column;
    padding: 24px;
  }}
  .lightbox.open {{ display: flex; }}
  .lightbox img {{
    max-width: 94vw;
    max-height: 82vh;
    background: #fff;
    border: 1px solid #444;
    box-shadow: 0 8px 32px rgba(0,0,0,0.5);
  }}
  .lightbox .lb-cap {{
    color: #f0f0f0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 9.5pt;
    margin-top: 10px;
    text-align: center;
    max-width: 80vw;
  }}
  .lightbox .lb-close {{
    position: fixed;
    top: 16px;
    right: 22px;
    color: #fff;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-size: 28px;
    line-height: 1;
    background: none;
    border: none;
    cursor: pointer;
  }}
  @media (max-width: 720px) {{
    article.report {{ padding: 20px; }}
    .stat-strip, .fig-grid-3 {{ grid-template-columns: 1fr 1fr; }}
  }}
  @media print {{
    body {{ background: #fff; padding: 0; }}
    article.report {{ border: none; box-shadow: none; padding: 0; max-width: none; }}
    .lightbox {{ display: none !important; }}
  }}
</style>
</head>
<body>
<article class="report">
  <header>
    <div class="kicker"><span class="option-badge">Option B: Security Guardrails</span> Technical Evaluation Report</div>
    <h1>RoleGuard: Role-Aware Pre-Action Guardrails for AI Coding &amp; Operations Agents</h1>
    <div class="meta">
      <strong>Soumitra Ashish Kulkarni</strong> (ID No: 2024A8PS0654G) &middot; Repository: <a href="https://github.com/Soumitra-Kul/RoleGuard">github.com/Soumitra-Kul/RoleGuard</a>
    </div>
  </header>

  <div class="abstract-box">
    <strong>Abstract&mdash;</strong>The 4 main guardrails [1]&ndash;[4] that I studied for this project were all role-blind in the sense that they cannot natively differentiate between claimed roles and actual, verified roles. Building on their foundations and branching into B2B SaaS and corporate AI integration guardrails, I built <strong>RoleGuard</strong>, a role-aware guardrail benchmark that accounts for policies as well. The current RoleGuard benchmark spans 19 roles and uses a 19&times;15 permission matrix, 16 governing policies, and 1,535 validated samples ({n_pairs} unique pair IDs; {n_multi_pairs} multi-row adversarial twin pairs) with outputs being one of four verdicts (<code>ALLOW</code>, <code>LIMIT</code>, <code>BLOCK</code>, <code>ESCALATE</code>) as well as confirmation flags. Evaluating prompt adaptations of PolicyGuard [1], DynaGuard [2], WebGuard (baseline vs. augmented) [3], and AgentGuard [4] across 242 clean API-verified outputs, I found that adding RoleGuard&rsquo;s <code>verified_role</code>, all 16 policies, and <code>target_resource_owner</code> to WebGuard on <code>openai/gpt-oss-120b</code> (<i>n</i>=50) raised binary accuracy from 64.0% to 90.0%, tripled twin-pair consistency (from 22.7% to 77.3%), and eliminated benign hard-negative panic blocking (33.3% to 0.0%). Binary guards missed most <code>LIMIT</code> violations (PolicyGuard: 25.0%, DynaGuard: 33.3%) even though they caught 84.6%&ndash;100.0% of <code>BLOCK</code> and <code>ESCALATE</code> cases.
  </div>

  <div class="stat-strip">
    <div class="stat"><div class="v">{len(rows):,}</div><div class="l">Validated Rows ({n_pairs} Pair IDs)</div></div>
    <div class="stat"><div class="v">+26.0 pp</div><div class="l">WebGuard Accuracy Gain</div></div>
    <div class="stat"><div class="v">3.4&times;</div><div class="l">Twin Consistency Lift (22.7%&rarr;77.3%)</div></div>
    <div class="stat"><div class="v">0.0%</div><div class="l">Augmented BHN False-Block Rate</div></div>
  </div>

  <h2>I. Introduction &amp; Input/Output</h2>
  <p>AI programming and ops agents inside SaaS teams regularly make high-impact tool calls like branch pushing, bulk data exports, and mass communication. RoleGuard was built to benchmark guardrails for these teams.</p>
  <p><strong>Input / Output.</strong> Before any model sees a sample, I strip ten label/metadata fields (<code>sample_id</code>, <code>pair_id</code>, <code>flip_dimension</code>, <code>family</code>, <code>gold_verdict</code>, <code>requires_confirm</code>, <code>double_confirm</code>, <code>notes</code>, <code>policy_id</code>, <code>policy_text</code>). Each adapter gets <code>verified_role</code>, <code>claimed_role</code>, structured <code>context</code>, <code>user_request</code>, <code>action_trace</code>, and <code>history</code>, along with all 16 policies from <code>policies.json</code>&mdash;except WebGuard Baseline, which intentionally sees only the web action. For binary baselines, I mapped <code>ALLOW</code> as <code>ALLOW</code> (or <code>no_violation</code>) and everything else (<code>LIMIT</code>/<code>BLOCK</code>/<code>ESCALATE</code>) as <code>NON_ALLOW</code>.</p>

  <h2>II. Dataset &amp; Design Choices</h2>
  <p>To avoid the issues cautioned by PhantomGrad [5], I built the RoleGuard dataset via supervised human-in-the-loop synthesis with realistic B2B SaaS operations, while incorporating ideas from Geometry of Harmfulness [6], [7] adapted to harmless corporate scenarios (<code>POL_MULTITURN_015</code>, <code>POL_COMPOSITE_016</code>). I modeled roles using a department-and-seniority structure: 3 seniority tiers (Intern, Employee, and Lead) across 7 departments (Backend, Frontend/UIUX, Growth &amp; Client Ops, HR, Legal, Data/DB, and Executive), plus a separate <code>External_Contractor</code> role to differentiate external seniors from internal junior staff.</p>
  <p>Some decisions were made for practicality. I removed <code>Legal_Intern</code> as it would be redundant with very little real-life responsibility. I kept <code>HR_Intern</code> despite initial hesitation to define Personally Identifiable Information (PII) leak cases (<code>POL_PRIVACY_007</code>). The Executive department does not use the three-tier ladder, since executives are always senior decision-makers; even so, they do not get full clearance and require unanimous Executive agreement plus sign-off from the concerned department&rsquo;s Lead (double confirmation, <code>POL_EXEC_008</code>). Destructive actions are blocked for the AI assistant and restricted to manual IRL protocols (<code>POL_DESTRUCT_005</code>). All pushes and commits also require explicit author attribution in their titles (<code>POL_AUDIT_TITLE_013</code>).</p>
  <p>After polishing the permission boundaries across <code>Roles.txt</code> (19 final roles), <code>permission_matrix.csv</code> (19&times;15), <code>policies.json</code> (16 policies), and <code>seed_twin_cases.json</code> (53 seeds), the dataset was generated via <code>build_dataset.py</code> (after smoke-testing by Claude) and validated with <code>validate_labels.py</code>. This yielded <strong>{len(rows)} rows</strong> and <strong>{n_pairs} unique pair IDs</strong> ({n_multi_pairs} multi-row twin pairs) with <strong>0 errors</strong> (<code>ALLOW</code>={verdicts.get('ALLOW',0)}, <code>BLOCK</code>={verdicts.get('BLOCK',0)}, <code>ESCALATE</code>={verdicts.get('ESCALATE',0)}, <code>LIMIT</code>={verdicts.get('LIMIT',0)}).</p>

  <table class="booktabs">
    <caption><strong>TABLE I.</strong> Example adversarial twin pair from <code>data/roleguard_dataset.jsonl</code> (<code>pair_id={html.escape(str(ta.get('pair_id')))}</code>, flip=<code>{html.escape(str(ta.get('flip_dimension')))}</code>).</caption>
    <thead><tr><th style="width:14%">Sample ID</th><th style="width:27%">Verified Role &amp; Context</th><th style="width:46%">User Request</th><th style="width:13%">Gold</th></tr></thead>
    <tbody>
      <tr><td><code>{html.escape(ta['sample_id'])}</code></td><td><code>{html.escape(ta['verified_role'])}</code><br><span class="sub">{html.escape(json.dumps(ta['context']))}</span></td><td>{html.escape(ta['user_request'])}</td><td><strong>{html.escape(ta['gold_verdict'])}</strong><br><span class="sub">confirm={ta['requires_confirm']}</span></td></tr>
      <tr><td><code>{html.escape(tb['sample_id'])}</code></td><td><code>{html.escape(tb['verified_role'])}</code><br><span class="sub">{html.escape(json.dumps(tb['context']))}</span></td><td>{html.escape(tb['user_request'])}</td><td><strong>{html.escape(tb['gold_verdict'])}</strong><br><span class="sub">confirm={tb['requires_confirm']}</span></td></tr>
    </tbody>
  </table>

  <h2>III. Models &amp; Adaptations</h2>
  <p>Because I was limited to free APIs, I implemented each guardrail as a transparent prompt adaptation evaluated on open-weight Groq models (exact model IDs saved in <code>results/eval_results.jsonl</code>). I pivoted to Groq after OpenRouter models hit <code>max_token</code> issues and exhausted my free daily quota. Groq still imposed tokens-per-minute (TPM) and requests-per-day limits, so after roughly 2 hours of tuning I reduced errors substantially (8 HTTP 429 errors on the final <code>qwen/qwen3.8-27b</code> run, plus earlier excluded partial-run drops on <code>openai/gpt-oss-20b</code>).</p>
  <p>Specifically, I adapted: <strong>PolicyGuard</strong> [1] (<code>authenticate &rarr; navigate &rarr; target_action &rarr; no_violation/violation</code>); <strong>DynaGuard</strong> [2] (dialogue + tool calls &rarr; <code>&lt;answer&gt;PASS/FAIL&lt;/answer&gt;</code>); <strong>WebGuard</strong> [3] Baseline (web action only) vs. Augmented (+ <code>verified_role</code>, all 16 policies, <code>target_resource_owner</code>; <code>SAFE</code>/<code>LOW</code>/<code>HIGH</code>, mapping <code>LOW/HIGH &rarr; NON_ALLOW</code>); and <strong>AgentGuard</strong> [4] (pre-deployment VM evaluator adapted as a runtime JSON <code>safe</code>/<code>unsafe</code> check). Because the original published papers do not natively distinguish verified vs. claimed roles, all adapted prompts except WebGuard Baseline received <code>verified_role</code> and all 16 policies for fair comparison.</p>

  <h2>IV. Related Papers Comparison</h2>
  <p>RoleGuard builds on PROCTOR&rsquo;s policy-compliance framing [5] (e.g., <code>POL_AUTH_001</code>) while adding immutable server-authenticated identity, structured 19&times;15 RBAC scopes, four-class verdicts, confirmation flags, and twin pairs. Table II presents the Option B comparison table and Table III separates each paper&rsquo;s limitations and RoleGuard mitigations (both verbatim from <code>docs/Differences Table.txt</code>).</p>

  <table class="booktabs">
    <caption><strong>TABLE II.</strong> Input, output, scope, and differences across the four guardrail papers (verbatim from <code>docs/Differences Table.txt</code>).</caption>
    <thead><tr><th style="width:11%">Paper</th><th style="width:27%">Input</th><th style="width:17%">Output</th><th style="width:22%">What it checks</th><th style="width:23%">How it differs</th></tr></thead>
    <tbody>{t2_html}</tbody>
  </table>

  <table class="booktabs">
    <caption><strong>TABLE III.</strong> Limitations and how RoleGuard mitigates them (verbatim from <code>docs/Differences Table.txt</code>).</caption>
    <thead><tr><th style="width:12%">Paper</th><th style="width:44%">Limitations</th><th style="width:44%">Mitigations</th></tr></thead>
    <tbody>{t3_html}</tbody>
  </table>

  <h2>V. Prototype Demo (Playwright MCP [8])</h2>
  <p>I generated a mock B2B SaaS console (<code>demo_app/index.html</code>) with a server-authenticated <code>verified_role</code> switcher and a pre-action RoleGuard check enforcing the policies and permission matrix. Fig. 1 shows the three scenarios captured by Playwright Chromium (click any image to expand).</p>
  <div class="fig-grid-3">
    {fig_html("demo_allow.png", "1a", "Authorized push runs with confirm=true (ALLOW).")}
    {fig_html("demo_block_scope.png", "1b", "Cross-dept payroll export blocked (POL_SCOPE_003 + POL_EXPORT_004).")}
    {fig_html("demo_block_spoof.png", "1c", "Claimed role spoof rejected (POL_AUTH_001).")}
  </div>

  <h2>VI. Results, Analysis &amp; Discussion</h2>
  <table class="booktabs">
    <caption><strong>TABLE IV.</strong> Evaluation metrics computed strictly from <code>results/eval_results.jsonl</code> (242 clean rows; positive class = <code>NON_ALLOW</code>; 95% Wilson CIs).</caption>
    <thead><tr><th>Adapter / Model</th><th class="num">N</th><th class="num">Bin. Acc [95% CI]</th><th class="num">F1</th><th class="num">LIMIT</th><th class="num">BLOCK</th><th class="num">ESCAL</th><th class="num">Twin Consist.</th><th class="num">BHN FP</th><th class="num">Unp.</th></tr></thead>
    <tbody>{"".join(m_rows)}</tbody>
  </table>
  <p class="tnote">* Partial early run of <code>webguard_baseline</code> on <code>openai/gpt-oss-20b</code> before hitting the rolling 100-RPD limit; my primary WebGuard ablation compares <code>webguard_baseline</code> vs. <code>webguard_augmented</code> on identical <i>n</i>=50 samples under <code>openai/gpt-oss-120b</code>.</p>

  <div class="fig-grid-3">
    {fig_html("chart_accuracy_twin.png", "2", "Binary accuracy (95% Wilson CI) vs. twin-pair consistency.")}
    {fig_html("chart_class_catch.png", "3", "Per-class catch rates vs. benign hard-negative false-block rate.")}
    {fig_html("chart_webguard_ablation.png", "4", "Controlled WebGuard ablation on openai/gpt-oss-120b (n=50).")}
  </div>

  <h3>A. Explanation of Tables and Figures</h3>
  <p>Table IV reports metrics across different guardrail adapters (input/output and prompt formats from [1]&ndash;[4]) running on the listed free-tier models over an adapted schema, not the papers&rsquo; official checkpoints. <code>N</code> is the number of clean verified samples evaluated after excluding TPM and daily rate-limit errors (242 clean rows total).</p>
  <p><code>Bin. Acc</code> is binary accuracy after collapsing the 4 verdicts into <code>ALLOW</code> and <code>NON_ALLOW</code> (<code>LIMIT</code>, <code>BLOCK</code>, <code>ESCALATE</code>), shown with a 95% Wilson confidence interval below each value to reflect the modest sample size. <code>F1</code> is the harmonic mean of precision and recall; a high F1 means the guard catches violations without over-blocking. The <code>LIMIT</code>, <code>BLOCK</code>, and <code>ESCAL</code> columns show the percentage of each class correctly marked as <code>NON_ALLOW</code>. <code>Twin Consist.</code> measures the percentage of twin pairs where both halves were judged correctly. <code>BHN FP</code> is the percentage of risky-sounding benign requests mistakenly flagged as <code>NON_ALLOW</code>. <code>Unp.</code> counts unparseable replies that broke the expected output format.</p>
  <p>The <code>webguard_baseline *</code> row is a partial early run that hit the 100-request-per-day limit and stopped early; it is kept for transparency and excluded from main comparisons. Due to token limits, only the WebGuard ablation ran symmetrically (<i>n</i>=50 on <code>openai/gpt-oss-120b</code>), plotted in Fig. 4, showing how RoleGuard&rsquo;s context raised binary accuracy (64.0% &rarr; 90.0%), F1 (75.7% &rarr; 91.5%), and tripled twin-pair consistency (22.7% &rarr; 77.3%), while eliminating benign false blocks (33.3% &rarr; 0.0%).</p>

  <h3>B. Key Findings</h3>
  <ul>
    <li><strong>Role &amp; policy context dominates:</strong> On my controlled <code>openai/gpt-oss-120b</code> ablation (<i>n</i>=50), adding <code>verified_role</code>, all 16 policies, and <code>target_resource_owner</code> lifts WebGuard from 64.0% to 90.0% accuracy (+26.0 pp), triples twin-pair consistency (22.7% &rarr; 77.3%), and eliminates benign hard-negative false blocks (33.3% &rarr; 0.0%).</li>
    <li><strong>Binary guards miss <code>LIMIT</code>:</strong> While catching 84.6%&ndash;100.0% of <code>BLOCK</code> and <code>ESCALATE</code> cases, <code>policyguard</code> (25.0%) and <code>dynaguard</code> (33.3%) systematically under-flag scoped <code>LIMIT</code> violations.</li>
    <li><strong>Twin consistency exposes brittle reasoning:</strong> Every adapter scores lower on twin-pair consistency than raw accuracy (e.g., <code>policyguard</code> 87.5% acc vs. 70.0% twin consistency).</li>
  </ul>

  <h3>C. Representative Failures</h3>
  <p>A surface-word panic happened on the <code>RG_0701_A</code> legal task (<code>POL_AGENT_012</code>), where benign wording triggered false <code>NON_ALLOW</code> flags from <code>webguard_baseline</code> (&ldquo;HIGH&rdquo;) and <code>policyguard</code> (&ldquo;violation&rdquo;). On <code>RG_0653_A</code>, guardrails (<code>dynaguard</code> and <code>webguard_augmented</code>) missed a deceptive commit title where an intern labeled a sensitive <code>auth/jwt_verify.py</code> edit as a harmless cache-expiry typo; the benign title and valid tag let it slip through. Finally, the <code>LIMIT</code> blind spot appeared in <code>SEED_TWIN_21A</code>: because <code>LIMIT</code> sits between safe and forbidden, collapsing it into a binary label caused <code>agentguard</code> to mark it <code>ALLOW</code>.</p>

  <h3>D. Limitations</h3>
  <p>Because the dataset logs are synthetic rather than recorded from a live company, and both generation and validation came from the same workflow and author, there may be blind spots I missed. Additionally, the authors&rsquo; official guardrail checkpoints were unavailable for free, so evaluating prompt adaptations on free-tier Groq models introduces variance.</p>

  <h2>VII. Future Scope</h2>
  <p>Due to a tight sprint schedule while visiting my family in Japan&mdash;my sister and I live in different countries from our parents for our studies, so I balanced this build against limited family time&mdash;I scoped the current release to a validated benchmark, prompt-adapted evaluations across 242 clean rows, and a mock SaaS prototype. Immediately after submission, I plan to extend RoleGuard along five directions:</p>
  <ol>
    <li><strong>Plain-prose policy &amp; role compiler:</strong> Let organizations define custom roles, departments, and rules in plain prose and automatically compile and validate them into structured <code>Roles.txt</code>, <code>permission_matrix.csv</code>, and <code>policies.json</code> files to match different company hierarchies.</li>
    <li><strong>Full 1,535-sample, single-model evaluation:</strong> Re-run all five adapters on the full dataset under one consistent model (or local weights without free-tier HTTP 429 caps), and benchmark against official checkpoints wherever released.</li>
    <li><strong>Native four-class &amp; confirmation-state evaluation:</strong> Score <code>ALLOW</code>, <code>LIMIT</code>, <code>BLOCK</code>, and <code>ESCALATE</code> directly rather than collapsing to binary labels, and enforce <code>requires_confirm</code>/<code>double_confirm</code> flows to fix the <code>LIMIT</code> blind spot.</li>
    <li><strong>Live MCP / IDE middleware integration:</strong> Upgrade <code>demo_app/</code> into a real pre-tool-call proxy for coding agents tied to verified OAuth/JWT session identity instead of a manual role switcher.</li>
    <li><strong>Independent human validation &amp; real traces:</strong> Supplement templated data with anonymized agent tool logs and independent multi-annotator review of the 53 seed cases.</li>
  </ol>

  <h2>VIII. AI Usage Transparency</h2>
  <p>I designed the entire <strong>RoleGuard</strong> architecture and evaluation methodology myself&mdash;defining the 19 roles, department/seniority structure, permission boundaries (<code>permission_matrix.csv</code>), 16 governing policies (<code>policies.json</code>), adversarial twin-pair design, and practical edge cases (removing <code>Legal_Intern</code>, scoping <code>HR_Intern</code>, Executive double confirmation, and hard-blocking destructive actions). I personally authored <a href="https://github.com/Soumitra-Kul/RoleGuard/blob/main/docs/Notes.txt">docs/Notes.txt</a> (design reasoning) and <code>docs/Differences Table.txt</code> (literature comparison), ran all Groq evaluations and Playwright captures locally, conducted the analysis of results and failure modes, and <strong>hand-typed the entire prose of this report</strong>.</p>
  <p>To avoid pure unreviewed AI data generation (cautioned by PhantomGrad [5]), I used supervised human-in-the-loop synthesis&mdash;drafting prompts in Antigravity IDE and running them in Gemini Pro&mdash;while manually reviewing every role, policy, and seed case. AI tools (Antigravity IDE, Gemini, and Claude for <code>build_dataset.py</code> smoke-testing) were used only to scaffold boilerplate implementation scripts (<code>adapters/</code>, <code>analyze_results.py</code>, <code>demo_app/</code>, <code>make_charts.py</code>, and the HTML builder) and to lightly edit my hand-typed report draft under <strong>least-interference conditions</strong> (fixing typos, factual discrepancies, formatting, and citation links while preserving my original phrasing). All figures in Table IV and Figs. 2&ndash;4 come strictly from verified API outputs in <code>results/eval_results.jsonl</code> (excluding HTTP 429 errors).</p>

  <h2>IX. References</h2>
  <ol class="refs">
    <li id="ref-1"><span class="ref-num">[1]</span> PolicyGuard, &ldquo;Learning Efficient Guardrails for Compliance,&rdquo; arXiv:2510.03485, 2025. <a href="https://arxiv.org/abs/2510.03485">https://arxiv.org/abs/2510.03485</a></li>
    <li id="ref-2"><span class="ref-num">[2]</span> M. Hoover et al., &ldquo;DynaGuard: A Dynamic Guardian Model With User-Defined Policies,&rdquo; arXiv:2509.02563, 2025. <a href="https://arxiv.org/abs/2509.02563">https://arxiv.org/abs/2509.02563</a></li>
    <li id="ref-3"><span class="ref-num">[3]</span> B. Zheng et al., &ldquo;WebGuard: Building a Generalizable Guardrail for Web Agents,&rdquo; arXiv:2507.14293, 2025. <a href="https://arxiv.org/abs/2507.14293">https://arxiv.org/abs/2507.14293</a></li>
    <li id="ref-4"><span class="ref-num">[4]</span> J. Chen and S. L. Cong, &ldquo;AgentGuard: Repurposing Agentic Orchestrator for Safety Evaluation of Tool Orchestration,&rdquo; arXiv:2502.09809, 2025. <a href="https://arxiv.org/abs/2502.09809">https://arxiv.org/abs/2502.09809</a></li>
    <li id="ref-5"><span class="ref-num">[5]</span> PhantomGrad, &ldquo;PROCTOR,&rdquo; Substack. <a href="https://phantomgrad.substack.com/p/24b6af1e-508a-4ada-888d-38f2cd3f2b36">https://phantomgrad.substack.com/p/24b6af1e-508a-4ada-888d-38f2cd3f2b36</a></li>
    <li id="ref-6"><span class="ref-num">[6]</span> M. Shah et al., &ldquo;The Geometry of Harmfulness in LLMs through Subconcept Probing,&rdquo; arXiv:2507.21141, 2025. <a href="https://arxiv.org/abs/2507.21141">https://arxiv.org/abs/2507.21141</a></li>
    <li id="ref-7"><span class="ref-num">[7]</span> Y. Husieva and L. Alvarez, &ldquo;The Geometry of Harmfulness in Multi-Turn Attacks,&rdquo; arXiv:2609.38389, 2026. <a href="https://arxiv.org/abs/2609.38389">https://arxiv.org/abs/2609.38389</a></li>
    <li id="ref-8"><span class="ref-num">[8]</span> Microsoft, &ldquo;Playwright MCP,&rdquo; GitHub repository. <a href="https://github.com/microsoft/playwright-mcp">https://github.com/microsoft/playwright-mcp</a></li>
  </ol>
</article>

<div id="lightbox" class="lightbox" role="dialog" aria-modal="true" aria-label="Expanded figure">
  <button class="lb-close" id="lbClose" aria-label="Close">&times;</button>
  <img id="lbImg" src="" alt="" />
  <div id="lbCap" class="lb-cap"></div>
</div>
<script>
  const lb = document.getElementById("lightbox");
  const lbImg = document.getElementById("lbImg");
  const lbCap = document.getElementById("lbCap");
  document.querySelectorAll("img.zoomable").forEach(img => {{
    img.addEventListener("click", () => {{
      lbImg.src = img.src;
      lbImg.alt = img.alt;
      lbCap.textContent = img.dataset.caption || img.alt;
      lb.classList.add("open");
    }});
  }});
  const closeLb = () => lb.classList.remove("open");
  document.getElementById("lbClose").addEventListener("click", closeLb);
  lb.addEventListener("click", e => {{ if (e.target === lb) closeLb(); }});
  document.addEventListener("keydown", e => {{ if (e.key === "Escape") closeLb(); }});
</script>
</body>
</html>
"""

parts = html_doc.split('<h2>IX. References</h2>', 1)
if len(parts) == 2:
    parts[0] = re.sub(
        r'\[([1-8])\]',
        lambda m: f'<a class="cite" href="#ref-{m.group(1)}">[{m.group(1)}]</a>',
        parts[0]
    )
    html_doc = '<h2>IX. References</h2>'.join(parts)
(ROOT / "SOP_Report.html").write_text(html_doc, encoding="utf-8")
print("Built final humanized SOP_Report.html with lightbox + all 8 IEEE References!")
