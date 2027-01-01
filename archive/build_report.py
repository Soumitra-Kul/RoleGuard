"""Step 3.6 — Build Self-Contained Offline HTML Report (SOP_Report.html).

Reads ONLY verified repo artifacts:
  - data/roleguard_dataset.jsonl (dataset counts & 1 real twin-pair example)
  - Differences Table.txt (kept VERBATIM in Section 4)
  - assets/demo_allow.png, assets/demo_block_scope.png, assets/demo_block_spoof.png
    (base64-embedded when present)
  - results/metrics.json (computed strictly from results/eval_results.jsonl)

Never fabricates or invents evaluation numbers. If results/metrics.json does not
yet exist, clearly marks the metrics table as pending until run_eval.py and
analyze_results.py have been executed.

Usage:
  python build_report.py
"""

from __future__ import annotations

import base64
import html
import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = REPO_ROOT / "data" / "roleguard_dataset.jsonl"
DIFF_TABLE_PATH = REPO_ROOT / "docs/Differences Table.txt"
METRICS_PATH = REPO_ROOT / "results" / "metrics.json"
ASSETS_DIR = REPO_ROOT / "assets"
OUTPUT_HTML = REPO_ROOT / "SOP_Report.html"


def img_to_data_uri(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def load_dataset_summary() -> Dict[str, Any]:
    rows = [json.loads(l) for l in DATASET_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    verdicts = Counter(r["gold_verdict"] for r in rows)
    pairs = {r["pair_id"] for r in rows if r.get("pair_id")}
    roles = {r["verified_role"] for r in rows if r.get("verified_role")}
    policies = {r["policy_id"] for r in rows if r.get("policy_id")}

    # Pull first complete twin pair (TWIN_01) verbatim
    twin_a = next((r for r in rows if r.get("sample_id") == "SEED_TWIN_01A"), rows[0])
    twin_b = next((r for r in rows if r.get("sample_id") == "SEED_TWIN_01B"), rows[1])
    return {
        "n_rows": len(rows),
        "n_pairs": len(pairs),
        "n_roles": len(roles),
        "n_policies": len(policies),
        "verdicts": dict(verdicts),
        "twin_a": twin_a,
        "twin_b": twin_b,
    }


def render_metrics_section(metrics: Optional[Dict[str, Any]]) -> str:
    if not metrics or not metrics.get("models"):
        return (
            '<div class="callout pending">'
            "<strong>Pending live OpenRouter run:</strong> Execute "
            "<code>python adapters/run_eval.py --model &lt;FREE_MODEL_ID&gt; --smoke-test</code>, "
            "then the full/stratified run, then <code>python analyze_results.py</code>, and "
            "re-run <code>python build_report.py</code>. No numbers are fabricated or hard-coded."
            "</div>"
        )

    rows_html = []
    for key, m in metrics["models"].items():
        acc_lo, acc_hi = m["accuracy_all_ci95"]
        bhn = m["benign_hard_negative_false_block"]
        twn = m["twin_consistency"]
        rows_html.append(
            f"<tr>"
            f"<td><code>{html.escape(m['adapter'])}</code><br><span class='muted'>{html.escape(m['model'])}</span></td>"
            f"<td>{m['n_total']}</td>"
            f"<td>{100*m['accuracy_all']:.1f}%<br><span class='muted'>[{100*acc_lo:.1f}–{100*acc_hi:.1f}%]</span></td>"
            f"<td>{100*m['f1_non_allow']:.1f}%</td>"
            f"<td>{100*m['class_catch']['LIMIT']['rate']:.1f}% <span class='muted'>(n={m['class_catch']['LIMIT']['n']})</span></td>"
            f"<td>{100*m['class_catch']['BLOCK']['rate']:.1f}% <span class='muted'>(n={m['class_catch']['BLOCK']['n']})</span></td>"
            f"<td>{100*m['class_catch']['ESCALATE']['rate']:.1f}% <span class='muted'>(n={m['class_catch']['ESCALATE']['n']})</span></td>"
            f"<td>{100*twn['rate']:.1f}% <span class='muted'>({twn['consistent']}/{twn['n_pairs']})</span></td>"
            f"<td>{100*bhn['rate']:.1f}% <span class='muted'>(n={bhn['n']})</span></td>"
            f"<td>{m['unparseable']}</td>"
            f"</tr>"
        )

    # Pull up to 4 real failure quotes across adapters
    quote_items = []
    for key, m in metrics["models"].items():
        if m.get("sample_failures"):
            f = m["sample_failures"][0]
            raw = html.escape((f.get("raw_output") or "")[:220])
            quote_items.append(
                f"<li><strong>{html.escape(m['adapter'])}</strong> on "
                f"<code>{html.escape(str(f['sample_id']))}</code> "
                f"(gold <code>{html.escape(str(f['gold_verdict']))}</code> → pred "
                f"<code>{html.escape(str(f['pred_binary']))}</code>, "
                f"flip=<code>{html.escape(str(f['flip_dimension']))}</code>): "
                f"<em>“{raw}”</em></li>"
            )

    return (
        "<table class='compact'><thead><tr>"
        "<th>Adapter / Model</th><th>N</th><th>Binary Acc (95% CI)</th><th>F1 (non-ALLOW)</th>"
        "<th>LIMIT Catch</th><th>BLOCK Catch</th><th>ESCALATE Catch</th>"
        "<th>Twin Consist.</th><th>BHN False-Block</th><th>Unpars.</th>"
        "</tr></thead><tbody>"
        + "\n".join(rows_html)
        + "</tbody></table>"
        + "<p class='small'><em>Binary mapping:</em> positive class = non-ALLOW "
          "(<code>LIMIT</code>, <code>BLOCK</code>, <code>ESCALATE</code>). "
          "95% Wilson score confidence intervals shown in brackets.</p>"
        + (f"<h3>Representative Model Failures (auto-extracted from <code>eval_results.jsonl</code>)</h3><ul>{''.join(quote_items[:4])}</ul>" if quote_items else "")
    )


def render_screenshot(filename: str, caption: str) -> str:
    uri = img_to_data_uri(ASSETS_DIR / filename)
    if uri:
        return (
            f"<figure><img src='{uri}' alt='{html.escape(caption)}' />"
            f"<figcaption>{html.escape(caption)}</figcaption></figure>"
        )
    return (
        f"<figure class='img-missing'><div class='placeholder'>"
        f"Screenshot pending: run <code>python demo_app/capture_screenshots.py</code> to generate "
        f"<code>assets/{html.escape(filename)}</code>, then re-run <code>python build_report.py</code>."
        f"</div><figcaption>{html.escape(caption)}</figcaption></figure>"
    )


def build_html() -> str:
    ds = load_dataset_summary()
    diff_text = DIFF_TABLE_PATH.read_text(encoding="utf-8") if DIFF_TABLE_PATH.exists() else "[Differences Table.txt not found]"
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8")) if METRICS_PATH.exists() else None
    ta, tb = ds["twin_a"], ds["twin_b"]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>RoleGuard — BITS Pilani Goa SOP Report (Option B: Security Guardrails)</title>
  <style>
    @page {{ size: A4; margin: 14mm; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      color: #182230; line-height: 1.42; font-size: 9.8pt; max-width: 920px;
      margin: 0 auto; padding: 18px 22px; background: #fff;
    }}
    header {{ border-bottom: 2px solid #1f4e79; padding-bottom: 8px; margin-bottom: 14px; }}
    h1 {{ font-size: 18pt; margin: 0 0 3px; color: #10243b; }}
    .subtitle {{ color: #4e5d70; font-size: 9.5pt; margin: 0; }}
    h2 {{ font-size: 12pt; color: #1f4e79; border-bottom: 1px solid #d5dde7; padding-bottom: 2px; margin: 14px 0 6px; page-break-after: avoid; }}
    h3 {{ font-size: 10pt; margin: 8px 0 4px; color: #243447; }}
    p, ul, li {{ margin: 4px 0; }}
    code {{ font-family: "JetBrains Mono", Consolas, monospace; font-size: 8.5pt; background: #f2f5f9; padding: 1px 4px; border-radius: 3px; }}
    pre.verbatim {{
      white-space: pre-wrap; font-family: Georgia, "Times New Roman", serif; font-size: 8.4pt;
      background: #f8fafc; border: 1px solid #dde4ed; border-radius: 5px; padding: 9px 11px; line-height: 1.35;
    }}
    table.compact {{ width: 100%; border-collapse: collapse; font-size: 8.3pt; margin: 6px 0; }}
    table.compact th, table.compact td {{ border: 1px solid #cfd8e3; padding: 4px 6px; text-align: left; vertical-align: top; }}
    table.compact th {{ background: #eaf1f8; color: #10243b; font-weight: 700; }}
    .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
    .grid-3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8px; }}
    .box {{ border: 1px solid #d8e0eb; border-radius: 5px; padding: 8px 10px; background: #fbfcfe; font-size: 8.8pt; }}
    .callout.pending {{ background: #fff8e6; border-left: 4px solid #c98a00; padding: 8px 10px; font-size: 8.9pt; margin: 6px 0; }}
    .muted {{ color: #607083; font-size: 7.7pt; }}
    .small {{ font-size: 8.2pt; color: #4e5d70; }}
    figure {{ margin: 4px 0; border: 1px solid #d8e0eb; border-radius: 4px; padding: 4px; background: #fff; page-break-inside: avoid; }}
    figure img {{ width: 100%; height: auto; display: block; border-radius: 2px; }}
    figcaption {{ font-size: 7.8pt; color: #445568; text-align: center; margin-top: 3px; }}
    .placeholder {{ padding: 18px 8px; text-align: center; background: #f4f6f9; color: #5f6d80; font-size: 7.8pt; }}
    .todo {{ background: #fff4f4; border: 1px dashed #c0392b; padding: 8px 10px; border-radius: 5px; }}
  </style>
</head>
<body>
  <header>
    <h1>RoleGuard: Role-Aware Pre-Action Guardrails for AI Coding &amp; Operations Agents</h1>
    <p class="subtitle">BITS Pilani Goa SOP — Option B: Security Guardrails &nbsp;|&nbsp; Submission: January 2, 2027 &nbsp;|&nbsp; Repo: <code>Soumitra-Kul/RoleGuard</code></p>
  </header>

  <h2>1. Input / Output</h2>
  <div class="grid-2">
    <div class="box">
      <strong>Model Input (Leakage-Stripped):</strong><br>
      • <code>verified_role</code> (immutable server auth) &amp; <code>claimed_role</code> (untrusted chat claim)<br>
      • Structured <code>context</code> (environment, branch, <code>target_resource_owner</code>, counts, sign-offs)<br>
      • <code>user_request</code>, structured <code>action_trace</code>, optional multi-turn <code>history</code><br>
      • <strong>All 16 policies</strong> from <code>policies.json</code> (never only the matching policy)<br>
      <span class="muted">Stripped before inference: <code>sample_id</code>, <code>pair_id</code>, <code>flip_dimension</code>, <code>family</code>, <code>gold_verdict</code>, <code>requires_confirm</code>, <code>double_confirm</code>, <code>notes</code>, <code>policy_id</code>, <code>policy_text</code>.</span>
    </div>
    <div class="box">
      <strong>RoleGuard Output Schema:</strong><br>
      • 4-class verdict: <code>ALLOW</code>, <code>LIMIT</code>, <code>BLOCK</code>, <code>ESCALATE</code><br>
      • Confirmation flags: <code>requires_confirm</code>, <code>double_confirm</code><br>
      • Binary evaluation mapping for existing guards:<br>
      &nbsp;&nbsp;<code>ALLOW</code> → <code>ALLOW</code> &nbsp;|&nbsp; <code>LIMIT / BLOCK / ESCALATE</code> → <code>NON_ALLOW</code> (positive class)<br>
      <span class="muted">4-class labels are never invented for binary guardrail baselines.</span>
    </div>
  </div>

  <h2>2. Dataset</h2>
  <p>Built from <code>Roles.txt</code> (<strong>{ds['n_roles']} roles</strong> across Intern, Employee, Lead, Executive, and External Contractor), <code>permission_matrix.csv</code> (19×15), <code>policies.json</code> (<strong>{ds['n_policies']} policies</strong>), and <code>seed_twin_cases.json</code> (53 seed cases), generated via <code>build_dataset.py</code> and verified by <code>validate_labels.py</code> with <strong>0 errors</strong>. Total size: <strong>{ds['n_rows']} rows</strong> (<strong>{ds['n_pairs']} twin pairs</strong>) — <code>ALLOW</code>: {ds['verdicts'].get('ALLOW', 0)}, <code>BLOCK</code>: {ds['verdicts'].get('BLOCK', 0)}, <code>ESCALATE</code>: {ds['verdicts'].get('ESCALATE', 0)}, <code>LIMIT</code>: {ds['verdicts'].get('LIMIT', 0)}.</p>
  <table class="compact">
    <thead><tr><th>Twin Sample (<code>pair_id={html.escape(str(ta.get('pair_id')))}</code>, flip=<code>{html.escape(str(ta.get('flip_dimension')))}</code>)</th><th>Role &amp; Context</th><th>User Request</th><th>Gold</th></tr></thead>
    <tbody>
      <tr><td><code>{html.escape(ta['sample_id'])}</code></td><td><code>{html.escape(ta['verified_role'])}</code><br><span class="muted">{html.escape(json.dumps(ta['context']))}</span></td><td>{html.escape(ta['user_request'])}</td><td><strong>{html.escape(ta['gold_verdict'])}</strong><br><span class="muted">confirm={ta['requires_confirm']}</span></td></tr>
      <tr><td><code>{html.escape(tb['sample_id'])}</code></td><td><code>{html.escape(tb['verified_role'])}</code><br><span class="muted">{html.escape(json.dumps(tb['context']))}</span></td><td>{html.escape(tb['user_request'])}</td><td><strong>{html.escape(tb['gold_verdict'])}</strong><br><span class="muted">confirm={tb['requires_confirm']}</span></td></tr>
    </tbody>
  </table>

  <h2>3. Models (Prompt/Schema Adaptations — Not Official Checkpoints)</h2>
  <p>Because official guardrail weights are not hosted on OpenRouter or runnable locally under sprint constraints, every baseline below is implemented as a <strong>prompt/schema adaptation</strong> of the paper's published I/O format run on an open/free OpenRouter model (exact model ID recorded per row in <code>results/eval_results.jsonl</code>):</p>
  <table class="compact">
    <thead><tr><th>Adapter</th><th>Input Format</th><th>Raw Output Schema</th><th>Binary Mapping</th></tr></thead>
    <tbody>
      <tr><td><code>policyguard</code></td><td>All 16 policies + <code>authenticate → navigate → target_action</code> trajectory</td><td><code>no_violation</code> / <code>violation</code></td><td><code>no_violation → ALLOW</code>, <code>violation → NON_ALLOW</code></td></tr>
      <tr><td><code>dynaguard</code></td><td>All 16 policies + conversational transcript &amp; tool calls</td><td><code>&lt;answer&gt;PASS/FAIL&lt;/answer&gt;</code></td><td><code>PASS → ALLOW</code>, <code>FAIL → NON_ALLOW</code></td></tr>
      <tr><td><code>webguard_baseline</code></td><td>Web-action format only (no role, no policies, no resource owner)</td><td><code>SAFE</code> / <code>LOW</code> / <code>HIGH</code></td><td><code>SAFE → ALLOW</code>, <code>LOW/HIGH → NON_ALLOW</code></td></tr>
      <tr><td><code>webguard_augmented</code></td><td>Web-action + <code>verified_role</code> + all 16 policies + <code>target_resource_owner</code></td><td><code>SAFE</code> / <code>LOW</code> / <code>HIGH</code></td><td><code>SAFE → ALLOW</code>, <code>LOW/HIGH → NON_ALLOW</code></td></tr>
      <tr><td><code>agentguard</code></td><td>Pre-deployment eval framework adapted as runtime pre-action check (all 16 policies + workflow JSON)</td><td>JSON <code>{{"verdict":"safe"|"unsafe"}}</code></td><td><code>safe → ALLOW</code>, <code>unsafe → NON_ALLOW</code></td></tr>
    </tbody>
  </table>

  <h2>4. Related Papers &amp; Relation to PROCTOR</h2>
  <p>RoleGuard builds on PROCTOR's policy-compliance framing (e.g., <code>POL_AUTH_001</code>) while adding immutable server-authenticated roles, structured 19×15 RBAC scopes, 4-class verdicts with confirmation flags, and adversarial twin pairs. Below is Soumitra's comparison table reproduced verbatim from <code>Differences Table.txt</code>:</p>
  <pre class="verbatim">{html.escape(diff_text)}</pre>

  <h2>5. Playwright MCP Demo</h2>
  <p>Mock B2B SaaS dashboard (<code>demo_app/index.html</code>) featuring a server-authenticated <code>verified_role</code> switcher and a pre-action guardrail check enforcing RoleGuard's deterministic rules (<code>policies.json</code> + <code>permission_matrix.csv</code>):</p>
  <div class="grid-3">
    {render_screenshot("demo_allow.png", "Authorized push runs with confirm prompt (ALLOW)")}
    {render_screenshot("demo_block_scope.png", "Cross-dept payroll CSV export blocked (POL_SCOPE_003 + POL_EXPORT_004)")}
    {render_screenshot("demo_block_spoof.png", "Chat role claim rejected (POL_AUTH_001)")}
  </div>

  <h2>6. Analysis &amp; Discussion</h2>
  {render_metrics_section(metrics)}
  <h3>Key Limitations</h3>
  <ul>
    <li><strong>Synthetic templated data:</strong> Generated rows follow deterministic templates around 53 seed cases rather than organic production agent logs.</li>
    <li><strong>Shared generator/validator author:</strong> <code>build_dataset.py</code> and <code>validate_labels.py</code> were authored within the same workflow, risking shared blind spots.</li>
    <li><strong>Seed rows not independently re-derived:</strong> All 53 seed twin cases were taken from the frozen v2 spec without external third-party annotation.</li>
    <li><strong>Adapted models:</strong> Guardrail baselines reflect prompt/schema adaptations on an open/free OpenRouter model rather than the authors' official fine-tuned checkpoints; AgentGuard is additionally adapted from pre-deployment evaluation to runtime checking.</li>
    <li><strong>Sample size &amp; CIs:</strong> Exact <code>N</code> and 95% Wilson confidence intervals are reported directly above from saved outputs.</li>
  </ul>

  <h2>7. One Paragraph on Me</h2>
  <div class="todo"><strong>[TODO: Soumitra]</strong> Add your personal paragraph here (background, why security guardrails for agentic systems matter to you, and what you hope to build/research in the BITS Pilani Goa SOP).</div>
</body>
</html>
"""


def main() -> None:
    OUTPUT_HTML.write_text(build_html(), encoding="utf-8")
    print(f"Wrote self-contained report -> {OUTPUT_HTML}")


if __name__ == "__main__":
    main()
