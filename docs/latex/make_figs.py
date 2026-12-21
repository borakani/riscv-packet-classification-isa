# SPDX-License-Identifier: MIT
# Draws fig_kb.pdf and fig_configs.pdf from results.txt and results_rm.txt.
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def load(p):
    return [dict(t.split('=',1) for t in l.split()[1:]) for l in open(p) if l.startswith("RESULT")]
base = {(int(r['rules']), r['scenario'], r['build']): float(r['instr_per_pkt']) for r in load('results.txt')}
rm = {(int(r['rules']), r['scenario'], int(r['K']), int(r['B'])): float(r['instr_per_pkt']) for r in load('results_rm.txt')}
plt.rcParams.update({"font.family": "serif", "font.size": 7.5})

# Fig A: K x B, 1000 rules, no match
b = base[(1000, 'nomatch', 'baseline')]
cols = {4: "#E0955C", 8: "#C2561F", 16: "#923A14"}
fig, ax = plt.subplots(figsize=(3.45, 2.05))
Bs = [1, 32, 256]
for i, K in enumerate((4, 8, 16)):
    xs = [g * 4 + i for g in range(3)]
    vals = [b / rm[(1000, 'nomatch', K, B)] for B in Bs]
    ax.bar(xs, vals, 0.88, color=cols[K], label=f"K = {K}", zorder=3)
    for x, v in zip(xs, vals):
        ax.text(x, v + 0.25, f"{v:.1f}", ha="center", va="bottom", fontsize=6.3)
ax.axhline(1.0, color="#555555", lw=0.6, zorder=2)
ax.axhline(b / base[(1000, 'nomatch', 'custom')], color="#2B6CB0", lw=0.9, ls="--", zorder=2,
           label="ipmatch/inrange (1.17)")
ax.set_xticks([1, 5, 9], ["B = 1", "B = 32", "B = 256"])
ax.set_xlabel("burst size (packets)")
ax.set_ylabel("speedup vs. baseline")
ax.set_ylim(0, 15.5)
ax.legend(frameon=False, loc="upper left", fontsize=6.8)
ax.grid(axis="y", color="#dddddd", lw=0.5, zorder=0)
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout(pad=0.3)
fig.savefig("fig_kb.pdf"); fig.savefig("fig_kb.png", dpi=220)

# Fig B: all configs, custom vs rulematch K8 B32
fig, ax = plt.subplots(figsize=(3.45, 2.05))
labs, cu, r8 = [], [], []
for n in (10, 100, 1000):
    for s in ("early", "late", "nomatch"):
        bb = base[(n, s, 'baseline')]
        cu.append(bb / base[(n, s, 'custom')]); r8.append(bb / rm[(n, s, 8, 32)])
        labs.append(s.replace("nomatch", "none"))
x = [i + (i // 3) * 0.7 for i in range(9)]
ax.bar([v - 0.2 for v in x], cu, 0.38, color="#2B6CB0", label="ipmatch/inrange", zorder=3)
ax.bar([v + 0.2 for v in x], r8, 0.38, color="#C2561F", label="rulematch (K=8, B=32)", zorder=3)
for v, y in zip(x, r8):
    ax.text(v + 0.2, y + 0.12, f"{y:.1f}", ha="center", va="bottom", fontsize=5.8)
ax.axhline(1.0, color="#555555", lw=0.6, zorder=2)
ax.set_xticks(x, labs, fontsize=5.8)
for g, n in enumerate((10, 100, 1000)):
    ax.text(x[g * 3 + 1], -0.17, f"{n} rules", ha="center", va="top", fontsize=6.8, fontweight="bold",
            transform=ax.get_xaxis_transform())
ax.set_ylabel("speedup vs. baseline")
ax.set_ylim(0, 7.2)
ax.legend(frameon=False, loc="upper left", fontsize=6.5)
ax.grid(axis="y", color="#dddddd", lw=0.5, zorder=0)
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout(pad=0.3)
fig.savefig("fig_configs.pdf"); fig.savefig("fig_configs.png", dpi=220)
