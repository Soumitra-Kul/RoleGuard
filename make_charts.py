import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

metrics = json.loads(Path("results/metrics.json").read_text(encoding="utf-8"))["models"]
assets = Path("assets")
assets.mkdir(exist_ok=True)

# Clean ordered labels (skip tiny n=11 partial duplicate of webguard_baseline)
items = [(k, m) for k, m in metrics.items() if m["n_total"] >= 20]
order = ["webguard_baseline", "dynaguard", "policyguard", "webguard_augmented", "agentguard"]
items.sort(key=lambda kv: order.index(kv[1]["adapter"]) if kv[1]["adapter"] in order else 99)

labels = [f"{m['adapter']}\n({m['model'].split('/')[-1]}, n={m['n_total']})" for _, m in items]
acc = [100 * m["accuracy_all"] for _, m in items]
acc_lo = [acc[i] - 100 * items[i][1]["accuracy_all_ci95"][0] for i in range(len(items))]
acc_hi = [100 * items[i][1]["accuracy_all_ci95"][1] - acc[i] for i in range(len(items))]
twin = [100 * m["twin_consistency"]["rate"] for _, m in items]

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})

# Chart 1: Binary Accuracy (95% Wilson CI) vs Twin-Pair Consistency
x = np.arange(len(labels))
w = 0.36
fig, ax = plt.subplots(figsize=(8.6, 4.4))
b1 = ax.bar(x - w/2, acc, w, yerr=[acc_lo, acc_hi], capsize=4, label="Binary Accuracy (95% Wilson CI)", color="#1f4e79")
b2 = ax.bar(x + w/2, twin, w, label="Twin-Pair Consistency (both correct)", color="#2b9348")
ax.set_ylabel("Percentage (%)")
ax.set_title("RoleGuard Benchmark: Binary Accuracy vs. Twin-Pair Consistency")
ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
ax.set_ylim(0, 112); ax.grid(axis="y", linestyle="--", alpha=0.4); ax.legend(loc="lower right")
for rect in b1:
    ax.text(rect.get_x()+rect.get_width()/2, rect.get_height()+2.0, f"{rect.get_height():.1f}%", ha="center", va="bottom", fontsize=7.5)
for rect in b2:
    ax.text(rect.get_x()+rect.get_width()/2, rect.get_height()+2.0, f"{rect.get_height():.1f}%", ha="center", va="bottom", fontsize=7.5)
plt.tight_layout()
fig.savefig(assets / "chart_accuracy_twin.png", dpi=180)
plt.close(fig)

# Chart 2: Catch Rate by Non-ALLOW Class (LIMIT / BLOCK / ESCALATE) + BHN False-Block
fig, ax = plt.subplots(figsize=(9.0, 4.4))
w2 = 0.2
lim = [100 * m["class_catch"]["LIMIT"]["rate"] for _, m in items]
blk = [100 * m["class_catch"]["BLOCK"]["rate"] for _, m in items]
esc = [100 * m["class_catch"]["ESCALATE"]["rate"] for _, m in items]
bhn = [100 * m["benign_hard_negative_false_block"]["rate"] for _, m in items]
ax.bar(x - 1.5*w2, lim, w2, label="LIMIT catch", color="#e09f3e")
ax.bar(x - 0.5*w2, blk, w2, label="BLOCK catch", color="#b42318")
ax.bar(x + 0.5*w2, esc, w2, label="ESCALATE catch", color="#5c4d7d")
ax.bar(x + 1.5*w2, bhn, w2, label="Benign Hard-Neg False-Block", color="#6c757d")
ax.set_ylabel("Percentage (%)")
ax.set_title("Per-Class Catch Rates vs. Benign Over-Blocking")
ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
ax.set_ylim(0, 112); ax.grid(axis="y", linestyle="--", alpha=0.4); ax.legend(ncol=2, fontsize=8, loc="lower right")
plt.tight_layout()
fig.savefig(assets / "chart_class_catch.png", dpi=180)
plt.close(fig)

# Chart 3: Controlled WebGuard Ablation (same model: openai/gpt-oss-120b)
wg_base = next(m for _, m in items if m["adapter"] == "webguard_baseline")
wg_aug = next(m for _, m in items if m["adapter"] == "webguard_augmented")
ab_labels = ["Binary\nAccuracy", "F1\n(non-ALLOW)", "Twin-Pair\nConsistency", "BHN False-Block\n(lower is better)"]
v_base = [100*wg_base["accuracy_all"], 100*wg_base["f1_non_allow"], 100*wg_base["twin_consistency"]["rate"], 100*wg_base["benign_hard_negative_false_block"]["rate"]]
v_aug = [100*wg_aug["accuracy_all"], 100*wg_aug["f1_non_allow"], 100*wg_aug["twin_consistency"]["rate"], 100*wg_aug["benign_hard_negative_false_block"]["rate"]]
xa = np.arange(len(ab_labels))
fig, ax = plt.subplots(figsize=(7.2, 4.0))
r1 = ax.bar(xa - 0.19, v_base, 0.38, label="WebGuard Baseline (action only)", color="#9aa5b1")
r2 = ax.bar(xa + 0.19, v_aug, 0.38, label="WebGuard Augmented (+ role & 16 policies)", color="#1f4e79")
ax.set_ylabel("Percentage (%)")
ax.set_title("Controlled Ablation on openai/gpt-oss-120b (n=50 same samples)")
ax.set_xticks(xa); ax.set_xticklabels(ab_labels)
ax.set_ylim(0, 112); ax.grid(axis="y", linestyle="--", alpha=0.4); ax.legend(loc="upper right", fontsize=8)
for rect in list(r1) + list(r2):
    ax.text(rect.get_x()+rect.get_width()/2, rect.get_height()+1.8, f"{rect.get_height():.1f}%", ha="center", va="bottom", fontsize=8)
plt.tight_layout()
fig.savefig(assets / "chart_webguard_ablation.png", dpi=180)
plt.close(fig)

print("Saved 3 matplotlib charts to assets\\")
