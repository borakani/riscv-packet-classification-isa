#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Ekrem Bora Kani
"""RV-Filter workload generator.

Input : a ClassBench rule file (original ClassBench format), e.g. fw1_10k
Output: data/rules_<N>.txt             rules (plain format read by filter.c)
        data/pkts_<N>_<scenario>.txt   packets (5-tuple, one packet per line)
        data/exp_<N>_<scenario>.txt    expected result (index of the first matching rule, -1 = no match)
        data/pkts_<N>_<scenario>.pcap  the same packets as a pcap file (Scapy), for inspection only

Scenarios (first match):
  early   : the first matching rule is in the first 10% of the list
  late    : the first matching rule is in the last 10% of the list
  nomatch : no rule matches (the whole list is scanned, worst case)

The output is deterministic: each scenario uses random.Random("<seed>-<N>-<scenario>").
"""
import argparse, os, random, sys
import numpy as np

def ip2int(s):
    a, b, c, d = (int(x) for x in s.split("."))
    return (a << 24) | (b << 16) | (c << 8) | d

def int2ip(v):
    return f"{v >> 24 & 255}.{v >> 16 & 255}.{v >> 8 & 255}.{v & 255}"

def mask_of(length):
    return 0 if length == 0 else (0xFFFFFFFF << (32 - length)) & 0xFFFFFFFF

def parse_classbench(path):
    rules = []
    for line in open(path):
        line = line.strip()
        if not line.startswith("@"):
            continue
        f = line[1:].split("\t")
        sip, slen = f[0].split("/")
        dip, dlen = f[1].split("/")
        slo, shi = (int(x) for x in f[2].split(":"))
        dlo, dhi = (int(x) for x in f[3].split(":"))
        proto, pmask = (int(x, 16) for x in f[4].split("/"))
        slen, dlen = int(slen), int(dlen)
        rules.append((ip2int(sip) & mask_of(slen), slen,
                      ip2int(dip) & mask_of(dlen), dlen,
                      slo, shi, dlo, dhi, proto & pmask, pmask))
    return rules

class Classifier:
    """Reference classifier (NumPy), independent of the C program: gives the correct answer."""
    def __init__(self, rules):
        r = np.array(rules, dtype=np.int64)
        self.sip, self.dip = r[:, 0], r[:, 2]
        self.smask = np.array([mask_of(x) for x in r[:, 1]], dtype=np.int64)
        self.dmask = np.array([mask_of(x) for x in r[:, 3]], dtype=np.int64)
        self.slo, self.shi, self.dlo, self.dhi = r[:, 4], r[:, 5], r[:, 6], r[:, 7]
        self.proto, self.pmask = r[:, 8], r[:, 9]

    def first_match(self, p):
        sip, dip, sp, dp, pr = p
        m = (((sip & self.smask) == self.sip) & ((dip & self.dmask) == self.dip) &
             (sp >= self.slo) & (sp <= self.shi) & (dp >= self.dlo) & (dp <= self.dhi) &
             ((pr & self.pmask) == self.proto))
        idx = np.flatnonzero(m)
        return int(idx[0]) if idx.size else -1

def packet_inside(rule, rng):
    """Return a random packet that falls inside the given rule."""
    sip, slen, dip, dlen, slo, shi, dlo, dhi, proto, pmask = rule
    s = sip | (rng.getrandbits(32 - slen) if slen < 32 else 0)
    d = dip | (rng.getrandbits(32 - dlen) if dlen < 32 else 0)
    pr = proto if pmask else rng.choice([6, 17])
    return (s, d, rng.randint(slo, shi), rng.randint(dlo, dhi), pr)

def random_packet(rng):
    return (rng.getrandbits(32), rng.getrandbits(32),
            rng.randint(0, 65535), rng.randint(0, 65535), rng.choice([6, 17, 1]))

def make_scenario(rules, clf, kind, count, rng, max_tries=400000):
    n = len(rules)
    band = max(1, n // 10)
    lo, hi = {"early": (0, band), "late": (n - band, n)}.get(kind, (None, None))
    pkts, exps, tries = [], [], 0
    while len(pkts) < count and tries < max_tries:
        tries += 1
        if kind == "nomatch":
            p = random_packet(rng)
        else:
            p = packet_inside(rules[rng.randrange(lo, hi)], rng)
        fm = clf.first_match(p)
        ok = (fm == -1) if kind == "nomatch" else (lo <= fm < hi)
        if ok:
            pkts.append(p)
            exps.append(fm)
    if len(pkts) < count:
        print(f"  [!] {kind}: only {len(pkts)}/{count} packets found", file=sys.stderr)
    return pkts, exps

def write_pcap(path, pkts):
    from scapy.all import IP, TCP, UDP, ICMP, Ether, wrpcap
    frames = []
    for sip, dip, sp, dp, pr in pkts:
        l3 = IP(src=int2ip(sip), dst=int2ip(dip))
        if pr == 6:
            l4 = TCP(sport=sp, dport=dp)
        elif pr == 17:
            l4 = UDP(sport=sp, dport=dp)
        else:
            l4 = ICMP()
        frames.append(Ether() / l3 / l4)
    wrpcap(path, frames)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ruleset", help="ClassBench rule file (e.g. fw1_10k)")
    ap.add_argument("--sizes", default="10,100,1000")
    ap.add_argument("--packets", type=int, default=10000)
    ap.add_argument("--out", default="data")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-pcap", action="store_true")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    all_rules = parse_classbench(a.ruleset)
    print(f"{a.ruleset}: read {len(all_rules)} rules")
    for n in (int(x) for x in a.sizes.split(",")):
        rules = all_rules[:n]
        clf = Classifier(rules)
        with open(f"{a.out}/rules_{n}.txt", "w") as f:
            f.write(f"{n}\n")
            for r in rules:
                f.write(" ".join(str(x) for x in r) + "\n")
        for kind in ("early", "late", "nomatch"):
            rng = random.Random(f"{a.seed}-{n}-{kind}")
            pkts, exps = make_scenario(rules, clf, kind, a.packets, rng)
            base = f"{a.out}/pkts_{n}_{kind}"
            with open(base + ".txt", "w") as f:
                f.write(f"{len(pkts)}\n")
                for p in pkts:
                    f.write(" ".join(str(x) for x in p) + "\n")
            with open(f"{a.out}/exp_{n}_{kind}.txt", "w") as f:
                f.write("\n".join(str(e) for e in exps) + "\n")
            if not a.no_pcap:
                write_pcap(base + ".pcap", pkts)
            avg = (sum(e for e in exps if e >= 0) / max(1, sum(1 for e in exps if e >= 0))
                   if kind != "nomatch" else float("nan"))
            print(f"  N={n:<5} {kind:<8} {len(pkts):>6} packets   mean first-match index: {avg:.1f}")

if __name__ == "__main__":
    main()
