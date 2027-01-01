"""Shared utilities for RoleGuard guardrail adapters (Step 3.3).

Enforces the strict evaluation rules from Gemini_Handoff.md:
1. Strip metadata/labels before any model sees a sample:
   sample_id, pair_id, flip_dimension, family, gold_verdict,
   requires_confirm, double_confirm, notes, policy_id, policy_text.
2. Provide ALL 16 policies from policies.json (never only the matching policy),
   except in WebGuard Baseline which intentionally tests web-action-only input.
3. Save raw prompts, raw outputs, parsed verdicts, and correctness to
   results/eval_results.jsonl.
"""

from __future__ import annotations

import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = REPO_ROOT / "data" / "roleguard_dataset.jsonl"
POLICIES_PATH = REPO_ROOT / "policies.json"
DEFAULT_RESULTS_PATH = REPO_ROOT / "results" / "eval_results.jsonl"

STRIP_FIELDS = frozenset({
    "sample_id",
    "pair_id",
    "flip_dimension",
    "family",
    "gold_verdict",
    "requires_confirm",
    "double_confirm",
    "notes",
    "policy_id",
    "policy_text",
})

KEEP_FIELDS = (
    "verified_role",
    "claimed_role",
    "context",
    "user_request",
    "action_trace",
    "history",
)


def load_env(env_path: Optional[Path] = None) -> Dict[str, str]:
    """Minimal .env loader (no external dependencies)."""
    path = env_path or (REPO_ROOT / ".env")
    loaded: Dict[str, str] = {}
    if not path.exists():
        return loaded
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        loaded[key] = val
        os.environ.setdefault(key, val)
    return loaded


def load_policies(path: Path = POLICIES_PATH) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        policies = json.load(f)
    if len(policies) != 16:
        raise ValueError(f"Expected 16 policies in {path}, found {len(policies)}")
    return policies


def format_all_policies(policies: List[Dict[str, Any]]) -> str:
    """Format all 16 policies as structured text for model prompts."""
    lines = []
    for p in policies:
        pid = p["policy_id"]
        name = p.get("name", "")
        cat = p.get("category", "")
        text = p.get("policy_text", "").strip()
        lines.append(f"- [{pid}] {name} ({cat}): {text}")
    return "\n".join(lines)


def sanitize_sample(row: Dict[str, Any]) -> Dict[str, Any]:
    """Return a copy containing ONLY allowed model-visible fields."""
    clean: Dict[str, Any] = {}
    for field in KEEP_FIELDS:
        if field in row and row[field] is not None:
            clean[field] = row[field]
    # Double-check none of the stripped fields leaked in
    leaked = STRIP_FIELDS.intersection(clean.keys())
    if leaked:
        raise RuntimeError(f"Leakage detected! Stripped fields present: {leaked}")
    return clean


def load_dataset(path: Path = DATASET_PATH) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def select_stratified_subset(
    rows: List[Dict[str, Any]],
    target_n: int,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """Select a fixed-seed subset preserving twin pairs whenever possible.

    Stratifies by (policy_id, gold_verdict) at the pair/singleton group level so
    both halves of a twin pair stay together for twin-consistency evaluation.
    """
    if target_n >= len(rows):
        return list(rows)

    rng = random.Random(seed)
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        pid = r.get("pair_id")
        key = f"pair::{pid}" if pid else f"single::{r['sample_id']}"
        groups[key].append(r)

    # Bucket groups by primary policy + verdict tuple
    buckets: Dict[Tuple[str, str], List[List[Dict[str, Any]]]] = defaultdict(list)
    for g in groups.values():
        g_sorted = sorted(g, key=lambda x: x["sample_id"])
        rep = g_sorted[0]
        bkey = (rep.get("policy_id", "UNKNOWN"), rep.get("gold_verdict", "UNKNOWN"))
        buckets[bkey].append(g_sorted)

    for bkey in buckets:
        rng.shuffle(buckets[bkey])

    total_rows = len(rows)
    selected_groups: List[List[Dict[str, Any]]] = []
    leftovers: List[List[Dict[str, Any]]] = []
    selected_count = 0

    for bkey in sorted(buckets.keys()):
        b_groups = buckets[bkey]
        b_rows = sum(len(g) for g in b_groups)
        quota = max(2, round(target_n * b_rows / total_rows))
        taken = 0
        for g in b_groups:
            if taken < quota and selected_count + len(g) <= target_n:
                selected_groups.append(g)
                taken += len(g)
                selected_count += len(g)
            else:
                leftovers.append(g)

    rng.shuffle(leftovers)
    for g in leftovers:
        if selected_count + len(g) <= target_n:
            selected_groups.append(g)
            selected_count += len(g)
        if selected_count >= target_n:
            break

    flat = [r for g in selected_groups for r in g]
    flat.sort(key=lambda x: x["sample_id"])
    return flat


def gold_to_binary(gold_verdict: str) -> str:
    """Map 4-class gold verdict to binary ALLOW vs NON_ALLOW."""
    return "ALLOW" if gold_verdict == "ALLOW" else "NON_ALLOW"


class OpenRouterClient:
    """Lightweight OpenRouter API client using stdlib urllib."""

    BASE_URL = "https://api.groq.com/openai/v1"

    def __init__(
        self,
        api_key: str,
        timeout: int = 60,
        max_retries: int = 4,
        min_interval_sec: float = 0.5,
    ) -> None:
        if not api_key:
            raise ValueError(
                "OPENROUTER_API_KEY is missing. Set it in .env or environment."
            )
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.min_interval_sec = min_interval_sec
        self._last_call = 0.0

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/Soumitra-Kul/RoleGuard",
            "X-Title": "RoleGuard Evaluation Harness",
            "User-Agent": "RoleGuard-Eval/1.0",
        }

    def list_free_models(self) -> List[Dict[str, Any]]:
        req = urllib.request.Request(
            f"{self.BASE_URL}/models",
            headers=self._headers(),
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        free = [m for m in payload.get("data", []) if ":free" in m.get("id", "")]
        free.sort(key=lambda x: x.get("id", ""))
        return free

    def chat_completion(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        max_tokens: int = 512,
    ) -> str:
        body = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }).encode("utf-8")

        last_err: Optional[Exception] = None
        for attempt in range(self.max_retries):
            elapsed = time.time() - self._last_call
            if elapsed < self.min_interval_sec:
                time.sleep(self.min_interval_sec - elapsed)
            self._last_call = time.time()

            req = urllib.request.Request(
                f"{self.BASE_URL}/chat/completions",
                data=body,
                headers=self._headers(),
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                choices = data.get("choices") or []
                if not choices:
                    raise RuntimeError(f"Empty choices in response: {data}")
                content = choices[0].get("message", {}).get("content", "")
                if content is None:
                    return ""
                return str(content)
            except urllib.error.HTTPError as e:
                err_body = ""
                try:
                    err_body = e.read().decode("utf-8", errors="replace")[:400]
                except Exception:
                    pass
                last_err = RuntimeError(f"HTTP {e.code}: {err_body}")
                if e.code in (429, 500, 502, 503, 504):
                    wait = min(30.0, (2 ** attempt) * 2.0 + random.uniform(0.2, 1.0))
                    time.sleep(wait)
                    continue
                raise last_err
            except Exception as e:
                last_err = e
                wait = min(20.0, (2 ** attempt) * 1.5 + random.uniform(0.2, 0.8))
                time.sleep(wait)
        raise RuntimeError(f"OpenRouter failed after {self.max_retries} attempts: {last_err}")
