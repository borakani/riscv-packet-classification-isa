#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""results.txt (baseline and custom on Spike) -> table on screen, results.csv, speedup.png"""
import sys, csv

rows = {}
for line in open(sys.argv[1] if len(sys.argv) > 1 else "results.txt"):
    if not line.startswith("RESULT"):
        continue
    kv = dict(tok.split("=", 1) for tok in line.split()[1:])
    rows[(int(kv["rules"]), kv["scenario"], kv["build"])] = kv

order = [(n, s) for n in (10, 100, 1000) for s in ("early", "late", "nomatch")]
out = []
print(f"{'rules':>5} {'scenario':<8} | {'base i/pkt':>10} {'cust i/pkt':>10} | "
      f"{'base i/rule':>11} {'cust i/rule':>11} | {'speedup':>7} | correct")
print("-" * 92)
for n, s in order:
    b, c = rows.get((n, s, "baseline")), rows.get((n, s, "custom"))
    if not b or not c:
        continue
    bi, ci = float(b["instr_per_pkt"]), float(c["instr_per_pkt"])
    sp = bi / ci if ci else float("nan")
    ok = "OK" if b["correct"].split("/")[0] == b["correct"].split("/")[1] and \
                 c["correct"].split("/")[0] == c["correct"].split("/")[1] else "MISMATCH"
    print(f"{n:>5} {s:<8} | {bi:>10.1f} {ci:>10.1f} | {float(b['instr_per_rule']):>11.2f} "
          f"{float(c['instr_per_rule']):>11.2f} | {sp:>6.2f}x | {ok}")
    out.append([n, s, bi, ci, b["instr_per_rule"], c["instr_per_rule"], f"{sp:.3f}",
                b["correct"], c["correct"]])

with open("results.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["rules", "scenario", "base_instr_per_pkt", "custom_instr_per_pkt",
                "base_instr_per_rule", "custom_instr_per_rule", "speedup",
                "base_correct", "custom_correct"])
    w.writerows(out)
print("\nwrote results.csv")

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    labels = [f"{n}\n{s}" for n, s, *_ in out]
    x = np.arange(len(out))
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.bar(x - 0.2, [r[2] for r in out], 0.4, label="baseline")
    ax.bar(x + 0.2, [r[3] for r in out], 0.4, label="custom (ipmatch/inrange)")
    ax.set_yscale("log")
    ax.set_xticks(x, labels, fontsize=8)
    ax.set_ylabel("instructions / packet (log)")
    ax.legend()
    for i, r in enumerate(out):
        ax.text(i, max(r[2], r[3]) * 1.15, f"{float(r[6]):.2f}x", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig("speedup.png", dpi=200)
    print("wrote speedup.png")
except ImportError:
    print("(matplotlib not installed, figure skipped)")
