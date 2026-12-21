#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""results.txt (baseline/custom) + results_rm.txt (rulematch) -> tables on screen and results_rm.csv"""
import sys, csv

def load(path):
    rows = []
    for line in open(path):
        if line.startswith("RESULT"):
            rows.append(dict(tok.split("=", 1) for tok in line.split()[1:]))
    return rows

base = {}
for r in load(sys.argv[1] if len(sys.argv) > 1 else "results.txt"):
    base[(int(r["rules"]), r["scenario"], r["build"])] = float(r["instr_per_pkt"])
rm = {}
bad = []
for r in load(sys.argv[2] if len(sys.argv) > 2 else "results_rm.txt"):
    key = (int(r["rules"]), r["scenario"], int(r["K"]), int(r["B"]))
    rm[key] = float(r["instr_per_pkt"])
    a, b = r["correct"].split("/")
    if a != b:
        bad.append((key, r["correct"]))

ns, scen, Ks, Bs = (10, 100, 1000), ("early", "late", "nomatch"), (4, 8, 16), (1, 32, 256)

print("Correctness:", "all runs correct" if not bad else f"ERRORS: {bad}")
print()
print("Table 1: K = 8 by burst size (instructions per packet, speedup over baseline in parentheses)")
print(f"{'rules':>5} {'scenario':<8} | {'baseline':>9} {'custom':>9} | " +
      " ".join(f"{'B=' + str(B):>15}" for B in Bs))
print("-" * 100)
for n in ns:
    for s in scen:
        b, c = base.get((n, s, "baseline")), base.get((n, s, "custom"))
        if b is None or c is None:
            continue
        cells = []
        for B in Bs:
            v = rm.get((n, s, 8, B))
            cells.append(f"{v:>7.1f} ({b / v:4.1f}x)" if v else f"{'-':>15}")
        print(f"{n:>5} {s:<8} | {b:>9.1f} {c:>9.1f} | " + " ".join(cells))

print()
print("Table 2: 1000 rules, no match (worst case): speedup over baseline, K x B")
b = base.get((1000, "nomatch", "baseline"))
print(f"{'':>6} " + " ".join(f"{'B=' + str(B):>8}" for B in Bs))
for K in Ks:
    print(f"{'K=' + str(K):>6} " + " ".join(
        f"{b / rm[(1000, 'nomatch', K, B)]:>7.2f}x" if (1000, 'nomatch', K, B) in rm else f"{'-':>8}"
        for B in Bs))

with open("results_rm.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["rules", "scenario", "K", "B", "rulematch_instr_per_pkt",
                "baseline_instr_per_pkt", "custom_instr_per_pkt", "speedup_vs_baseline"])
    for (n, s, K, B), v in sorted(rm.items()):
        bb, cc = base.get((n, s, "baseline")), base.get((n, s, "custom"))
        w.writerow([n, s, K, B, v, bb, cc, f"{bb / v:.3f}" if bb else ""])
print("\nwrote results_rm.csv")
