// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Ekrem Bora Kani
/* Unit test for ipmatch and inrange: 12 boundary cases, run on Spike. */
#include <stdio.h>
#include <stdint.h>

/* --- new instructions (custom-0 = 0x0B) --- */
static inline uint64_t ipmatch(uint64_t ip, uint64_t packed) {
    uint64_t r;
    asm volatile(".insn r 0x0B, 0, 0, %0, %1, %2" : "=r"(r) : "r"(ip), "r"(packed));
    return r;
}
static inline uint64_t inrange(uint64_t ports, uint64_t bounds) {
    uint64_t r;
    asm volatile(".insn r 0x0B, 1, 0, %0, %1, %2" : "=r"(r) : "r"(ports), "r"(bounds));
    return r;
}

/* --- packing (done once per rule, when the rules are loaded) --- */
static uint64_t pack_ip(uint32_t ip, int len) {
    uint32_t mask = (len == 0) ? 0 : (0xFFFFFFFFu << (32 - len));
    return ((uint64_t)mask << 32) | (ip & mask);
}
static uint64_t pack_bounds(uint16_t slo, uint16_t shi, uint16_t dlo, uint16_t dhi) {
    return ((uint64_t)slo << 48) | ((uint64_t)shi << 32) | ((uint64_t)dlo << 16) | dhi;
}
static uint64_t pack_ports(uint16_t sp, uint16_t dp) { return ((uint64_t)sp << 16) | dp; }

#define IP(a,b,c,d) (((uint32_t)(a)<<24)|((uint32_t)(b)<<16)|((uint32_t)(c)<<8)|(uint32_t)(d))

static int fails = 0, total = 0;
static void check(const char *name, uint64_t got, uint64_t exp) {
    total++;
    if (got != exp) fails++;
    printf("%-42s got=%lu exp=%lu  %s\n", name, (unsigned long)got, (unsigned long)exp,
           got == exp ? "OK" : "FAIL");
}

int main(void) {
    uint64_t r24 = pack_ip(IP(192,168,1,0), 24);
    check("ipmatch 192.168.1.77 in 192.168.1.0/24", ipmatch(IP(192,168,1,77), r24), 1);
    check("ipmatch 192.168.2.1  in 192.168.1.0/24", ipmatch(IP(192,168,2,1),  r24), 0);
    check("ipmatch 8.8.8.8      in 0.0.0.0/0",      ipmatch(IP(8,8,8,8), pack_ip(0, 0)), 1);
    uint64_t r32 = pack_ip(IP(10,0,0,5), 32);
    check("ipmatch 10.0.0.5     in 10.0.0.5/32",    ipmatch(IP(10,0,0,5), r32), 1);
    check("ipmatch 10.0.0.6     in 10.0.0.5/32",    ipmatch(IP(10,0,0,6), r32), 0);

    uint64_t web = pack_bounds(0, 65535, 80, 80);
    check("inrange (12345,80)   src any, dst 80",   inrange(pack_ports(12345, 80), web), 1);
    check("inrange (12345,81)   src any, dst 80",   inrange(pack_ports(12345, 81), web), 0);
    uint64_t hi = pack_bounds(0, 65535, 1024, 65535);
    check("inrange (5,1024)     dst 1024-65535",    inrange(pack_ports(5, 1024), hi), 1);
    check("inrange (5,1023)     dst 1024-65535",    inrange(pack_ports(5, 1023), hi), 0);
    check("inrange (5,65535)    dst 1024-65535",    inrange(pack_ports(5, 65535), hi), 1);
    uint64_t dns = pack_bounds(53, 53, 0, 65535);
    check("inrange (53,9999)    src 53, dst any",   inrange(pack_ports(53, 9999), dns), 1);
    check("inrange (54,9999)    src 53, dst any",   inrange(pack_ports(54, 9999), dns), 0);

    printf("\n%d/%d tests passed%s\n", total - fails, total, fails ? "  <-- FAILURES" : "");
    return fails;
}
