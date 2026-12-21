// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Ekrem Bora Kani
/*
 * RV-Filter: 5-tuple, first-match packet filter.
 *
 *   (no flag)    : baseline, plain C
 *   -DCUSTOM     : matching loop uses the ipmatch / inrange custom instructions
 *   -DRULEMATCH  : rules are checked in blocks of K with ruleload + rulematch,
 *                  packets are processed in bursts of B
 *   -DBOARD      : measure with Linux perf counters and a clock instead of the
 *                  instret CSR (for real hardware, where user-mode counter
 *                  access is disabled)
 *
 * Usage: filter <rules.txt> <pkts.txt> <exp.txt> [K B]
 *   K = table size (rules per block, 1..64), B = burst size (packets)
 *
 * All builds share the same loading code. Only the classification loop is
 * measured; reading the files and packing the rules are outside the measured
 * region.
 *
 * Note: this is the exact program logic used for the published results. The
 * compiler's code for the measured loop depends on the whole of main(), so
 * even edits outside the loop can change the instruction counts; keep the
 * logic unchanged when reproducing. Input files are trusted (see README).
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>

#ifdef BOARD
/* Real board: Linux does not let user programs read the instret/cycle CSRs
   directly, so the same region is measured with perf counters and a clock. */
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <linux/perf_event.h>
static int pf_ins = -1, pf_cyc = -1;
static struct timespec ts0, ts1;
static int perf_open(uint64_t cfg) {
    struct perf_event_attr a;
    memset(&a, 0, sizeof a);
    a.type = PERF_TYPE_HARDWARE; a.size = sizeof a; a.config = cfg;
    a.disabled = 1; a.exclude_kernel = 1; a.exclude_hv = 1;
    return (int)syscall(SYS_perf_event_open, &a, 0, -1, -1, 0);
}
static void board_start(void) {
    pf_ins = perf_open(PERF_COUNT_HW_INSTRUCTIONS);
    pf_cyc = perf_open(PERF_COUNT_HW_CPU_CYCLES);
    if (pf_ins < 0 || pf_cyc < 0) printf("warning: could not open perf counters, measuring time only\n");
    if (pf_ins >= 0) { ioctl(pf_ins, PERF_EVENT_IOC_RESET, 0); ioctl(pf_ins, PERF_EVENT_IOC_ENABLE, 0); }
    if (pf_cyc >= 0) { ioctl(pf_cyc, PERF_EVENT_IOC_RESET, 0); ioctl(pf_cyc, PERF_EVENT_IOC_ENABLE, 0); }
    clock_gettime(CLOCK_MONOTONIC, &ts0);
}
static void board_stop(uint64_t *ins, uint64_t *cyc, uint64_t *ns) {
    clock_gettime(CLOCK_MONOTONIC, &ts1);
    if (pf_ins >= 0) ioctl(pf_ins, PERF_EVENT_IOC_DISABLE, 0);
    if (pf_cyc >= 0) ioctl(pf_cyc, PERF_EVENT_IOC_DISABLE, 0);
    *ins = 0; *cyc = 0;
    if (pf_ins >= 0 && read(pf_ins, ins, sizeof *ins) != sizeof *ins) *ins = 0;
    if (pf_cyc >= 0 && read(pf_cyc, cyc, sizeof *cyc) != sizeof *cyc) *cyc = 0;
    *ns = (uint64_t)(ts1.tv_sec - ts0.tv_sec) * 1000000000ull + (uint64_t)(ts1.tv_nsec - ts0.tv_nsec);
}
#endif

#if defined(RULEMATCH)
#define BUILD_NAME "rulematch"
#define CUSTOM 1   /* the rulematch build uses the same packed rule format */
#elif defined(CUSTOM)
#define BUILD_NAME "custom"
#else
#define BUILD_NAME "baseline"
#endif

/* ---------------------------------------------------------------- */
/* Packet: fields lie next to each other as in a header.             */
/* sport and dport are adjacent, so one 32-bit load gives            */
/* (sport << 16) | dport on a little-endian machine.                 */
/* ---------------------------------------------------------------- */
typedef struct {
    uint32_t sip, dip;
    union {
        struct { uint16_t dport, sport; };
        uint32_t ports;
    };
    uint32_t proto;
} pkt_t;

/* Baseline rule: every field separate */
typedef struct {
    uint32_t sip, smask, dip, dmask;
    uint16_t slo, shi, dlo, dhi;
    uint32_t proto, pmask;
} rule_t;

/* Custom rule: the packed format the custom instructions expect */
typedef struct {
    uint64_t src;    /* (smask << 32) | (sip & smask)          */
    uint64_t dst;    /* (dmask << 32) | (dip & dmask)          */
    uint64_t ports;  /* slo | shi | dlo | dhi  (16 bits each)  */
    uint32_t proto, pmask;
} prule_t;

/* ---------------------------------------------------------------- */
/* Custom instructions (custom-0 opcode, 0x0B)                       */
/* ---------------------------------------------------------------- */
#if defined(__riscv)
static inline uint64_t ipmatch(uint64_t ip, uint64_t packed) {
    uint64_t r;
    asm(".insn r 0x0B, 0, 0, %0, %1, %2" : "=r"(r) : "r"(ip), "r"(packed));
    return r;
}
static inline uint64_t inrange(uint64_t ports, uint64_t bounds) {
    uint64_t r;
    asm(".insn r 0x0B, 1, 0, %0, %1, %2" : "=r"(r) : "r"(ports), "r"(bounds));
    return r;
}
static inline void ruleclr(void) {
    asm volatile(".insn r 0x0B, 2, 0, x0, x0, x0" ::: "memory");
}
static inline void ruleload(const void *rule, uint64_t slot) {
    asm volatile(".insn r 0x0B, 2, 0, x0, %0, %1" :: "r"(rule), "r"(slot) : "memory");
}
static inline int64_t rulematch(uint64_t ips, uint64_t pp) {
    int64_t r;
    asm volatile(".insn r 0x0B, 3, 0, %0, %1, %2" : "=r"(r) : "r"(ips), "r"(pp));
    return r;
}
static inline uint64_t read_instret(void) {
    uint64_t x;
    asm volatile("csrr %0, instret" : "=r"(x));
    return x;
}
#else
/* Not RISC-V (e.g. x86, for testing the program logic): the same behaviour in C */
static inline uint64_t ipmatch(uint64_t ip, uint64_t packed) {
    return ((uint32_t)ip & (uint32_t)(packed >> 32)) == (uint32_t)packed;
}
static inline uint64_t inrange(uint64_t ports, uint64_t b) {
    uint16_t sp = ports >> 16, dp = ports;
    return sp >= (uint16_t)(b >> 48) && sp <= (uint16_t)(b >> 32) &&
           dp >= (uint16_t)(b >> 16) && dp <= (uint16_t)b;
}
static uint64_t emu_tab[64][4], emu_valid;
static inline void ruleclr(void) { emu_valid = 0; }
static inline void ruleload(const void *rule, uint64_t slot) {
    const uint64_t *w = rule;
    for (int k = 0; k < 4; k++) emu_tab[slot & 63][k] = w[k];
    emu_valid |= 1ULL << (slot & 63);
}
static inline int64_t rulematch(uint64_t ips, uint64_t pp) {
    for (int i = 0; i < 64; i++) {
        if (!((emu_valid >> i) & 1)) continue;
        uint64_t *t = emu_tab[i];
        if (!ipmatch(ips >> 32, t[0]) || !ipmatch((uint32_t)ips, t[1])) continue;
        if (!inrange(((pp >> 24) & 0xffff) << 16 | ((pp >> 8) & 0xffff), t[2])) continue;
        if (((pp & 0xff) & (uint32_t)(t[3] >> 32)) != (uint32_t)t[3]) continue;
        return i;
    }
    return -1;
}
static inline uint64_t read_instret(void) { return 0; }
#endif

static uint32_t mask_of(unsigned len) {
    return len == 0 ? 0 : (uint32_t)(0xFFFFFFFFu << (32 - len));
}

/* ---------------------------------------------------------------- */
/* Classification: index of the first matching rule, or -1           */
/* ---------------------------------------------------------------- */
#ifndef CUSTOM
static int classify(const pkt_t *p, const rule_t *R, int n) {
    for (int i = 0; i < n; i++) {
        const rule_t *r = &R[i];
        if ((p->sip & r->smask) != r->sip) continue;
        if ((p->dip & r->dmask) != r->dip) continue;
        if (p->sport < r->slo || p->sport > r->shi) continue;
        if (p->dport < r->dlo || p->dport > r->dhi) continue;
        if ((p->proto & r->pmask) != r->proto) continue;
        return i;
    }
    return -1;
}
#else
__attribute__((unused))
static int classify(const pkt_t *p, const prule_t *R, int n) {
    for (int i = 0; i < n; i++) {
        const prule_t *r = &R[i];
        if (!ipmatch(p->sip, r->src)) continue;
        if (!ipmatch(p->dip, r->dst)) continue;
        if (!inrange(p->ports, r->ports)) continue;
        if ((p->proto & r->pmask) != r->proto) continue;
        return i;
    }
    return -1;
}
#endif

static FILE *open_or_die(const char *path) {
    FILE *f = fopen(path, "r");
    if (!f) { printf("cannot open: %s\n", path); exit(2); }
    return f;
}

int main(int argc, char **argv) {
    if (argc < 4) {
        printf("usage: %s rules.txt pkts.txt exp.txt [K B]\n", argv[0]);
        return 2;
    }

    /* ---- read and prepare the rules (not measured) ---- */
    FILE *f = open_or_die(argv[1]);
    int n;
    if (fscanf(f, "%d", &n) != 1) return 2;
#ifndef CUSTOM
    rule_t *R = malloc(sizeof(rule_t) * n);
#else
    prule_t *R = malloc(sizeof(prule_t) * n);
#endif
    for (int i = 0; i < n; i++) {
        unsigned long sip, slen, dip, dlen, slo, shi, dlo, dhi, proto, pmask;
        if (fscanf(f, "%lu %lu %lu %lu %lu %lu %lu %lu %lu %lu", &sip, &slen, &dip,
                   &dlen, &slo, &shi, &dlo, &dhi, &proto, &pmask) != 10) return 2;
        uint32_t sm = mask_of(slen), dm = mask_of(dlen);
#ifndef CUSTOM
        R[i] = (rule_t){ (uint32_t)sip & sm, sm, (uint32_t)dip & dm, dm,
                         slo, shi, dlo, dhi, proto, pmask };
#else
        R[i].src   = ((uint64_t)sm << 32) | ((uint32_t)sip & sm);
        R[i].dst   = ((uint64_t)dm << 32) | ((uint32_t)dip & dm);
        R[i].ports = ((uint64_t)slo << 48) | ((uint64_t)shi << 32) |
                     ((uint64_t)dlo << 16) | (uint64_t)dhi;
        R[i].proto = proto;
        R[i].pmask = pmask;
#endif
    }
    fclose(f);

    /* ---- read the packets ---- */
    f = open_or_die(argv[2]);
    int m;
    if (fscanf(f, "%d", &m) != 1) return 2;
    pkt_t *P = malloc(sizeof(pkt_t) * m);
    for (int i = 0; i < m; i++) {
        unsigned long sip, dip, sp, dp, pr;
        if (fscanf(f, "%lu %lu %lu %lu %lu", &sip, &dip, &sp, &dp, &pr) != 5) return 2;
        P[i].sip = sip; P[i].dip = dip;
        P[i].sport = sp; P[i].dport = dp; P[i].proto = pr;
    }
    fclose(f);
    int *res = malloc(sizeof(int) * m);
#ifdef RULEMATCH
    int K = argc > 4 ? atoi(argv[4]) : 8;
    int B = argc > 5 ? atoi(argv[5]) : 32;
    if (K < 1 || K > 64 || B < 1) { printf("K must be 1..64 and B >= 1\n"); return 2; }
    /* pending packets: the two operand registers of rulematch + packet index */
    typedef struct { uint64_t ips, pps; int64_t idx; } pend_t;
    pend_t *pq = malloc(sizeof(pend_t) * B);
#endif

    /* ---- MEASURED REGION: the classification loop only ---- */
#ifdef BOARD
    board_start();
#else
    uint64_t t0 = read_instret();
#endif
#ifndef RULEMATCH
    for (int i = 0; i < m; i++)
        res[i] = classify(&P[i], R, n);
#else
    /* Packets arrive in bursts of B. For each burst the rules are loaded
       into the table in blocks of K; every pending packet is compared with
       the block by one rulematch. A matched packet leaves the pending list. */
    for (int b0 = 0; b0 < m; b0 += B) {
        int nb = (m - b0 < B) ? m - b0 : B;
        for (int j = 0; j < nb; j++) {
            const pkt_t *p = &P[b0 + j];
            pq[j].ips = ((uint64_t)p->sip << 32) | p->dip;
            pq[j].pps = ((uint64_t)p->sport << 24) | ((uint64_t)p->dport << 8) | p->proto;
            pq[j].idx = b0 + j;
            res[b0 + j] = -1;
        }
        pend_t *end = pq + nb;                 /* end of the pending list */
        for (int blk = 0; blk < n && end > pq; blk += K) {
            int kk = (n - blk < K) ? n - blk : K;
            ruleclr();
            for (int j = 0; j < kk; j++)
                ruleload(&R[blk + j], j);
            for (pend_t *e = pq; e < end; ) {
                int64_t h = rulematch(e->ips, e->pps);
                if (h >= 0) { res[e->idx] = blk + (int)h; *e = *--end; }  /* matched: remove from the list */
                else e++;
            }
        }
    }
#endif
#ifdef BOARD
    uint64_t b_ins, b_cyc, b_ns;
    board_stop(&b_ins, &b_cyc, &b_ns);
#else
    uint64_t t1 = read_instret();
#endif
    /* ---------------------------------------------------- */

    /* ---- check against the reference results from Python ---- */
    f = open_or_die(argv[3]);
    int ok = 0;
    long checks = 0;
    for (int i = 0; i < m; i++) {
        int e;
        if (fscanf(f, "%d", &e) != 1) break;
        if (e == res[i]) ok++;
        else if (m - ok < 5) printf("  mismatch: packet %d  expected=%d  found=%d\n", i, e, res[i]);
        checks += (res[i] >= 0) ? res[i] + 1 : n;   /* number of rules looked at */
    }
    fclose(f);

#ifdef BOARD
    uint64_t instr = b_ins;
#else
    uint64_t instr = t1 - t0;
#endif
    printf("RESULT build=%s rules=%d pkts=%d instr=%lu instr_per_pkt=%.1f "
           "rules_checked=%ld instr_per_rule=%.2f correct=%d/%d",
           BUILD_NAME, n, m, (unsigned long)instr, (double)instr / m,
           checks, checks ? (double)instr / checks : 0.0, ok, m);
#ifdef RULEMATCH
    printf(" K=%d B=%d", K, B);
#endif
#ifdef BOARD
    printf(" cycles=%lu ns=%lu ns_per_pkt=%.1f cpi=%.3f",
           (unsigned long)b_cyc, (unsigned long)b_ns, (double)b_ns / m,
           b_ins ? (double)b_cyc / b_ins : 0.0);
#endif
    printf("\n");
    return ok == m ? 0 : 1;
}
