#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# RV-Filter: build the baseline and custom versions, run the 9 configurations
# on Spike and summarize the results (results.txt, results.csv, speedup.png).
set -euo pipefail
cd "$(dirname "$0")"
: "${RISCV:?set RISCV to the install prefix of Spike and pk}"
PK="$RISCV/riscv-none-elf/bin/pk"
CFLAGS="-O2 -march=rv64gc_zicsr_zifencei -mabi=lp64d"

riscv-none-elf-gcc $CFLAGS          -o filter_base   filter.c
riscv-none-elf-gcc $CFLAGS -DCUSTOM -o filter_custom filter.c
echo "built: filter_base, filter_custom"

: > results.txt
for n in 10 100 1000; do
  for s in early late nomatch; do
    for b in base custom; do
      line=$(spike "$PK" ./filter_$b data/rules_$n.txt data/pkts_${n}_$s.txt data/exp_${n}_$s.txt | grep RESULT)
      echo "$line scenario=$s" | tee -a results.txt
    done
  done
done
echo
python3 summarize.py results.txt
