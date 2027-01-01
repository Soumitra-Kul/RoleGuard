# RoleGuard

**Option B: Security Guardrails ? Role-Aware Pre-Action Guardrails for AI Coding & Operations Agents**

Author: **Soumitra Ashish Kulkarni** (ID No: `2024A8PS0654G`)  
Report: [`SOP_Report.html`](./SOP_Report.html) (interactive HTML with click-to-expand figures) | [`SOP_Report.pdf`](./SOP_Report.pdf) (printable PDF)

---

## Overview

Existing agent and web safety guardrails do not natively separate immutable, server-authenticated role identity (`verified_role`) from untrusted chat claims (`claimed_role`) or enforce fine-grained organizational scopes. **RoleGuard** addresses this gap with:

- **19 roles** across 7 departments (Backend, Frontend/UIUX, Growth & Client Ops, HR, Legal, Data/DB, Executive) plus `External_Contractor`
- **19x15 permission matrix** (`permission_matrix.csv`) and **16 governing policies** (`policies.json`)
- **1,535 validated samples** (`data/roleguard_dataset.jsonl`) built from **53 seed cases** (`seed_twin_cases.json`), covering **727 unique pair IDs** (718 multi-row adversarial twin pairs)
- **Four-class verdicts**: `ALLOW` (570), `BLOCK` (452), `ESCALATE` (293), `LIMIT` (220), plus confirmation flags (`requires_confirm`, `double_confirm`)

## Headline Results

Evaluated across **242 clean API-verified rows** (`results/eval_results.jsonl`, HTTP 429 rate-limit drops excluded; positive class = `NON_ALLOW`; 95% Wilson CIs):

| Adapter / Model | N | Bin. Acc | F1 | LIMIT | BLOCK | ESCAL | Twin Consist. | BHN FP |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `webguard_baseline` (`openai/gpt-oss-120b`) | 50 | 64.0% | 75.7% | 80.0% | 100.0% | 100.0% | 22.7% (5/22) | 33.3% |
| `dynaguard` (`openai/gpt-oss-20b`) | 41 | 85.4% | 90.5% | 33.3% | 84.6% | 100.0% | 76.9% (10/13) | 0.0% |
| `policyguard` (`openai/gpt-oss-20b`) | 48 | 87.5% | 88.0% | 25.0% | 87.5% | 100.0% | 70.0% (14/20) | 0.0% |
| `webguard_augmented` (`openai/gpt-oss-120b`) | 50 | 90.0% | 91.5% | 100.0% | 87.5% | 100.0% | 77.3% (17/22) | 0.0% |
| `agentguard` (`qwen/qwen3.8-27b`) | 42 | 97.6% | 97.9% | 75.0% | 100.0% | 100.0% | 93.3% (14/15) | 0.0% |

*Controlled ablation (`openai/gpt-oss-120b`, n=50):* Adding `verified_role`, all 16 policies, and `target_resource_owner` to WebGuard raised accuracy from **64.0% -> 90.0%** (+26.0 pp), tripled twin-pair consistency (**22.7% -> 77.3%**), and eliminated benign hard-negative false blocks (**33.3% -> 0.0%**).

## Repository Layout

```text
RoleGuard/
|-- README.md
|-- SOP_Report.html              # Final self-contained technical report
|-- build_final_report.py        # Generates SOP_Report.html from data, results, docs, and assets
|-- build_dataset.py             # Generates data/roleguard_dataset.jsonl from seeds & policies
|-- validate_labels.py           # Zero-error schema & label consistency validator
|-- analyze_results.py           # Computes metrics.json & failure_cases.md from eval outputs
|-- make_charts.py               # Generates matplotlib charts in assets/
|-- Roles.txt                    # 19 role definitions
|-- permission_matrix.csv        # 19x15 RBAC permission matrix
|-- policies.json                # 16 governing policies
|-- seed_twin_cases.json         # 53 curated adversarial seed cases
|-- adapters/                    # Prompt/schema adapters for PolicyGuard, DynaGuard, WebGuard, AgentGuard
|-- assets/                      # Demo screenshots & evaluation charts
|-- data/                        # Generated dataset (roleguard_dataset.jsonl) & audit sample
|-- demo_app/                    # Mock B2B SaaS console + Playwright screenshot script
|-- results/                     # API-verified eval logs, metrics.json, failure_cases.md
|-- docs/
|   |-- Notes.txt                # Early design notes & reasoning log
|   +-- Differences Table.txt    # Verbatim literature comparison table
+-- archive/                     # Early drafts, smoke-test audits, superseded scripts
```

## Quickstart

```powershell
# 1. Regenerate & validate dataset
python build_dataset.py
python validate_labels.py

# 2. Run analysis on saved evaluation outputs
python analyze_results.py

# 3. Rebuild self-contained HTML report (click any figure to expand)
python build_final_report.py
Start-Process SOP_Report.html
```

## References

1. PolicyGuard ? *Learning Efficient Guardrails for Compliance*, [arXiv:2510.03485](https://arxiv.org/abs/2510.03485)
2. DynaGuard ? *A Dynamic Guardian Model With User-Defined Policies*, [arXiv:2509.02563](https://arxiv.org/abs/2509.02563)
3. WebGuard ? *Building a Generalizable Guardrail for Web Agents*, [arXiv:2507.14293](https://arxiv.org/abs/2507.14293)
4. AgentGuard ? *Repurposing Agentic Orchestrator for Safety Evaluation of Tool Orchestration*, [arXiv:2502.09809](https://arxiv.org/abs/2502.09809)
5. PhantomGrad ? *PROCTOR*, [Substack](https://phantomgrad.substack.com/p/24b6af1e-508a-4ada-888d-38f2cd3f2b36)
6. M. Shah et al. ? *The Geometry of Harmfulness in LLMs through Subconcept Probing*, [arXiv:2507.21141](https://arxiv.org/abs/2507.21141)
7. Y. Husieva & L. Alvarez ? *The Geometry of Harmfulness in Multi-Turn Attacks*, [arXiv:2609.38389](https://arxiv.org/abs/2609.38389)
8. Microsoft ? *Playwright MCP*, [GitHub](https://github.com/microsoft/playwright-mcp)
