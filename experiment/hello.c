// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Ekrem Bora Kani
/* Smoke test: the toolchain works and the instret counter can be read. */
#include <stdio.h>
static inline unsigned long instret(void) {
    unsigned long x;
    asm volatile("csrr %0, instret" : "=r"(x));
    return x;
}
int main(void) {
    unsigned long a = instret();
    volatile int s = 0;
    for (int i = 0; i < 100; i++) s += i;
    unsigned long b = instret();
    printf("hello RISC-V! sum=%d, instructions=%lu\n", s, b - a);
    return 0;
}
