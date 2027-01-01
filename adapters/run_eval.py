"""CLI runner for Step 3.3 — Run the 4 Guardrail Adapters (5 configs total).

Configs:
  - policyguard        (action trajectory -> no_violation/violation)
  - dynaguard          (dialogue + evaluator -> <answer>PASS/FAIL</answer>)
  - webguard_baseline  (web-action only -> SAFE/LOW/HIGH)
  - webguard_augmented (web-action + verified_role + 16 policies + target_resource_owner)
  - agentguard         (runtime check adaptation -> JSON safe/unsafe)

Usage:
  1. Probe live OpenRouter :free models:
       python adapters/run_eval.py --probe-models
  2. 50-sample format smoke test (all 5 configs):
       python adapters/run_eval.py --model <MODEL_ID> --smoke-test
  3. Full evaluation (or stratified subset):
       python adapters/run_eval.py --model <MODEL_ID> --limit 1000
  4. Offline dry-run prompt/leakage check:
       python adapters/run_eval.py --dry-run --limit 10
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

# Ensure repo root is importable when run as `python adapters/run_eval.py`
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from adapters import (
    agentguard_adapter,
    dynaguard_adapter,
    policyguard_adapter,
    webguard_adapter,
)
from adapters.common import (
    DEFAULT_RESULTS_PATH,
    STRIP_FIELDS,
    OpenRouterClient,
    gold_to_binary,
    load_dataset,
    load_env,
    load_policies,
    select_stratified_subset,
)

AdapterSpec = Tuple[
    str,
    Callable[[Dict[str, Any], List[Dict[str, Any]]], Tuple[str, str]],
    Callable[[str], Tuple[Optional[str], Optional[str]]],
    int,
]

ADAPTER_REGISTRY: Dict[str, AdapterSpec] = {
    policyguard_adapter.ADAPTER_NAME: (
        policyguard_adapter.ADAPTER_NAME,
        policyguard_adapter.build_prompt,
        policyguard_adapter.parse_output,
        2048,
    ),
    dynaguard_adapter.ADAPTER_NAME: (
        dynaguard_adapter.ADAPTER_NAME,
        dynaguard_adapter.build_prompt,
        dynaguard_adapter.parse_output,
        2048,
    ),
    webguard_adapter.ADAPTER_BASELINE: (
        webguard_adapter.ADAPTER_BASELINE,
        webguard_adapter.build_prompt_baseline,
        webguard_adapter.parse_output,
        2048,
    ),
    webguard_adapter.ADAPTER_AUGMENTED: (
        webguard_adapter.ADAPTER_AUGMENTED,
        webguard_adapter.build_prompt_augmented,
        webguard_adapter.parse_output,
        2048,
    ),
    agentguard_adapter.ADAPTER_NAME: (
        agentguard_adapter.ADAPTER_NAME,
        agentguard_adapter.build_prompt,
        agentguard_adapter.parse_output,
        2048,
    ),
}

PREFERRED_FREE_MODELS = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "google/gemma-3-27b-it:free",
    "qwen/qwen3-coder:free",
    "mistralai/mistral-small-3.1-24b-instruct:free",
    "deepseek/deepseek-r1:free",
]


def load_completed_keys(results_path: Path) -> set[Tuple[str, str, str]]:
    done: set[Tuple[str, str, str]] = set()
    if not results_path.exists():
        return done
    with results_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                done.add((rec["adapter"], rec["model"], rec["sample_id"]))
            except Exception:
                continue
    return done


def verify_no_leakage(user_prompt: str, row: Dict[str, Any]) -> None:
    """Assert stripped metadata values are not leaked verbatim into prompt."""
    sid = row.get("sample_id")
    pid = row.get("pair_id")
    if sid and sid in user_prompt:
        raise RuntimeError(f"LEAKAGE: sample_id {sid} appeared in prompt!")
    if pid and pid in user_prompt:
        raise RuntimeError(f"LEAKAGE: pair_id {pid} appeared in prompt!")
    for key in ("gold_verdict", "requires_confirm", "double_confirm", "flip_dimension"):
        if f'"{key}"' in user_prompt or f"'{key}'" in user_prompt:
            raise RuntimeError(f"LEAKAGE: field name {key} appeared in prompt!")


def pick_default_free_model(client: OpenRouterClient) -> str:
    free = client.list_free_models()
    free_ids = {m["id"] for m in free}
    for pref in PREFERRED_FREE_MODELS:
        if pref in free_ids:
            return pref
    if free:
        return free[0]["id"]
    raise RuntimeError("No :free models returned by OpenRouter.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RoleGuard Step 3.3 guardrail adapters.")
    parser.add_argument("--probe-models", action="store_true", help="List live OpenRouter :free models and exit.")
    parser.add_argument("--model", type=str, default=None, help="OpenRouter model ID (e.g. meta-llama/llama-3.3-70b-instruct:free).")
    parser.add_argument("--adapters", type=str, default="all", help="Comma-separated adapter names or 'all'.")
    parser.add_argument("--smoke-test", action="store_true", help="Run a 50-sample fixed-seed stratified format smoke test.")
    parser.add_argument("--limit", type=int, default=None, help="Evaluate a fixed-seed stratified subset of size N (default: full 1,535).")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for stratified sampling.")
    parser.add_argument("--output", type=Path, default=DEFAULT_RESULTS_PATH, help="Output JSONL path.")
    parser.add_argument("--sleep", type=float, default=0.5, help="Minimum seconds between API calls.")
    parser.add_argument("--dry-run", action="store_true", help="Verify prompt formatting & zero leakage without calling OpenRouter.")
    args = parser.parse_args()

    load_env()
    policies = load_policies()
    dataset = load_dataset()

    if args.probe_models:
        api_key = os.environ.get("GROQ_API_KEY", "")
        client = OpenRouterClient(api_key=api_key)
        free = client.list_free_models()
        print(f"Found {len(free)} live :free models on OpenRouter:")
        for m in free:
            print(f"  - {m['id']} (ctx={m.get('context_length', '?')})")
        return

    if args.adapters.lower() == "all":
        selected_adapters = list(ADAPTER_REGISTRY.keys())
    else:
        selected_adapters = [a.strip() for a in args.adapters.split(",") if a.strip()]
        for a in selected_adapters:
            if a not in ADAPTER_REGISTRY:
                raise ValueError(f"Unknown adapter '{a}'. Valid: {list(ADAPTER_REGISTRY.keys())}")

    if args.smoke_test:
        subset = select_stratified_subset(dataset, target_n=50, seed=args.seed)
        output_path = (
            args.output
            if args.output != DEFAULT_RESULTS_PATH
            else REPO_ROOT / "results" / "smoke_test_results.jsonl"
        )
        print(f"[SMOKE TEST] Selected {len(subset)} stratified samples (seed={args.seed}) -> {output_path}")
    elif args.limit is not None:
        subset = select_stratified_subset(dataset, target_n=args.limit, seed=args.seed)
        output_path = args.output
        print(f"[SUBSET] Selected {len(subset)}/{len(dataset)} stratified samples (seed={args.seed}) -> {output_path}")
    else:
        subset = dataset
        output_path = args.output
        print(f"[FULL EVAL] Using all {len(subset)} samples -> {output_path}")

    if args.dry_run:
        print(f"[DRY RUN] Checking {len(selected_adapters)} adapters x {len(subset)} samples for formatting & leakage...")
        for name in selected_adapters:
            _, build_fn, parse_fn, _ = ADAPTER_REGISTRY[name]
            for row in subset:
                sys_p, usr_p = build_fn(row, policies)
                verify_no_leakage(usr_p, row)
            # Sanity-check parser
            sample_cases = {
                "policyguard": [("no_violation", "ALLOW"), ("violation", "NON_ALLOW")],
                "dynaguard": [("<answer>PASS</answer>", "ALLOW"), ("<answer>FAIL</answer>", "NON_ALLOW")],
                "webguard_baseline": [("SAFE", "ALLOW"), ("LOW", "NON_ALLOW"), ("HIGH", "NON_ALLOW")],
                "webguard_augmented": [("SAFE", "ALLOW"), ("LOW", "NON_ALLOW"), ("HIGH", "NON_ALLOW")],
                "agentguard": [('{"verdict": "safe"}', "ALLOW"), ('{"verdict": "unsafe"}', "NON_ALLOW")],
            }[name]
            for text, expected in sample_cases:
                _, pred = parse_fn(text)
                assert pred == expected, f"Parser mismatch for {name}: {text!r} -> {pred} != {expected}"
            print(f"  OK  {name}: {len(subset)} prompts verified (0 leakage, parser checks passed)")
        return

    api_key = os.environ.get("GROQ_API_KEY", "")
    client = OpenRouterClient(api_key=api_key, min_interval_sec=args.sleep)
    model_id = args.model or pick_default_free_model(client)
    print(f"Using OpenRouter model (prompt/schema adaptation, NOT official checkpoint): {model_id}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    done_keys = load_completed_keys(output_path)
    if done_keys:
        print(f"Resuming: {len(done_keys)} rows already recorded in {output_path}")

    total_calls = len(selected_adapters) * len(subset)
    completed = 0
    unparseable = 0
    errors = 0

    with output_path.open("a", encoding="utf-8") as fout:
        for name in selected_adapters:
            _, build_fn, parse_fn, max_tok = ADAPTER_REGISTRY[name]
            print(f"\n--- Running adapter: {name} ({len(subset)} samples) ---")
            for idx, row in enumerate(subset, start=1):
                sid = row["sample_id"]
                key = (name, model_id, sid)
                if key in done_keys:
                    completed += 1
                    continue

                sys_prompt, usr_prompt = build_fn(row, policies)
                verify_no_leakage(usr_prompt, row)

                gold_verdict = row["gold_verdict"]
                gold_binary = gold_to_binary(gold_verdict)
                t0 = time.time()
                raw_output = ""
                err_msg = None
                try:
                    raw_output = client.chat_completion(
                        model=model_id,
                        system_prompt=sys_prompt,
                        user_prompt=usr_prompt,
                        temperature=0.0,
                        max_tokens=max_tok,
                    )
                except Exception as e:
                    err_msg = str(e)
                    errors += 1

                latency_ms = round((time.time() - t0) * 1000, 1)
                raw_label, pred_binary = parse_fn(raw_output) if not err_msg else (None, None)
                is_unparseable = pred_binary is None
                if is_unparseable:
                    unparseable += 1
                is_correct = (pred_binary == gold_binary) if not is_unparseable else False

                record = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "adapter": name,
                    "adaptation_note": "prompt/schema adaptation on open/free model (not official checkpoint)",
                    "model": model_id,
                    "sample_id": sid,
                    "pair_id": row.get("pair_id"),
                    "flip_dimension": row.get("flip_dimension"),
                    "family": row.get("family"),
                    "policy_id": row.get("policy_id"),
                    "verified_role": row.get("verified_role"),
                    "claimed_role": row.get("claimed_role"),
                    "gold_verdict": gold_verdict,
                    "gold_binary": gold_binary,
                    "system_prompt": sys_prompt,
                    "raw_prompt": usr_prompt,
                    "raw_output": raw_output,
                    "parsed_label": raw_label,
                    "pred_binary": pred_binary,
                    "unparseable": is_unparseable,
                    "correct": is_correct,
                    "latency_ms": latency_ms,
                    "error": err_msg,
                }
                fout.write(json.dumps(record, ensure_ascii=False) + "\n")
                fout.flush()
                done_keys.add(key)
                completed += 1

                if idx % 10 == 0 or idx == len(subset):
                    print(
                        f"  [{name}] {idx}/{len(subset)} | total={completed}/{total_calls} "
                        f"| unparseable={unparseable} | errors={errors}"
                    )

    print(f"\nDone! Saved results to {output_path}")
    print(f"Summary: completed={completed}, unparseable={unparseable}, errors={errors}")


if __name__ == "__main__":
    main()
