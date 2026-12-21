#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Board measurements + Spike results -> medians, CPI and time estimates.

Usage: python3 summarize_board.py results_board.txt results.txt results_rm.txt
"""
import sys, statistics, csv

F_GHZ = 1.8   # Orange Pi RV2, governor = performance, 1800 MHz; change for another board

def load(path):
    out = []
    for line in open(path):
        if line.startswith("RESULT"):
            out.append(dict(tok.split("=", 1) for tok in line.split()[1:]))
    return out

board, spike, rm = {}, {}, {}
for r in load(sys.argv[1]):
    board.setdefault((int(r["rules"]), r["scenario"]), []).append(r)
for r in load(sys.argv[2]):
    spike[(int(r["rules"]), r["scenario"], r["build"])] = float(r["instr_per_pkt"])
if len(sys.argv) > 3:
    for r in load(sys.argv[3]):
        rm[(int(r["rules"]), r["scenario"], int(r["K"]), int(r["B"]))] = float(r["instr_per_pkt"])

print(f"Board at {F_GHZ} GHz, baseline, median of the repetitions\n")
print(f"{'rules':>5} {'scenario':<8} | {'board instr':>11} {'Spike instr':>11} {'diff':>6} | "
      f"{'CPI':>5} {'ns/pkt':>8} | {'est. ns/pkt: custom':>21} {'rulematch K8 B32':>17}")
print("-" * 112)
rows = []
for n in (10, 100, 1000):
    for s in ("early", "late", "nomatch"):
        rs = board.get((n, s))
        if not rs:
            continue
        bad = [r for r in rs if r["correct"].split("/")[0] != r["correct"].split("/")[1]]
        ins = statistics.median(float(r["instr_per_pkt"]) for r in rs)
        cpi = statistics.median(float(r["cpi"]) for r in rs)
        ns = statistics.median(float(r["ns_per_pkt"]) for r in rs)
        sb = spike.get((n, s, "baseline"))
        sc = spike.get((n, s, "custom"))
        srm = rm.get((n, s, 8, 32))
        # estimate: Spike instruction count x CPI measured on the board / frequency
        est_c = sc * cpi / F_GHZ if sc and cpi else None
        est_r = srm * cpi / F_GHZ if srm and cpi else None
        diff = f"{(ins - sb) / sb * 100:+5.1f}%" if sb and ins else "   -"
        fmt = lambda v: f"{v:.1f}" if v is not None else "-"
        print(f"{n:>5} {s:<8} | {ins:>11.1f} {sb if sb else 0:>11.1f} {diff:>6} | "
              f"{cpi:>5.2f} {ns:>8.1f} | {fmt(est_c):>21} {fmt(est_r):>17}"
              + ("   <-- WRONG RESULTS" if bad else ""))
        rows.append([n, s, ins, sb, cpi, ns, est_c, est_r])

with open("results_board.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["rules", "scenario", "board_instr_per_pkt", "spike_instr_per_pkt", "cpi",
                "board_ns_per_pkt", "est_custom_ns_per_pkt", "est_rulematch_k8_b32_ns_per_pkt"])
    w.writerows(rows)
print("\nwrote results_board.csv")
print(f"Note: estimate = Spike instruction count x board CPI / {F_GHZ} GHz, assuming one cycle per new instruction.")
