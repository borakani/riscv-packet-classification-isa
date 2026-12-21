#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# RV-Filter: build the rulematch version and run the 9 configurations for
# K in {4,8,16} and B in {1,32,256} on Spike (results_rm.txt, results_rm.csv).
# Run run_all.sh first: the summary compares against results.txt.
set -euo pipefail
cd "$(dirname "$0")"
: "${RISCV:?set RISCV to the install prefix of Spike and pk}"
PK="$RISCV/riscv-none-elf/bin/pk"
CFLAGS="-O2 -march=rv64gc_zicsr_zifencei -mabi=lp64d"

riscv-none-elf-gcc $CFLAGS -DRULEMATCH -o filter_rm filter.c
echo "built: filter_rm"

: > results_rm.txt
for n in 10 100 1000; do
  for s in early late nomatch; do
    for K in 4 8 16; do
      for B in 1 32 256; do
        line=$(spike "$PK" ./filter_rm data/rules_$n.txt data/pkts_${n}_$s.txt data/exp_${n}_$s.txt $K $B | grep RESULT)
        echo "$line scenario=$s" | tee -a results_rm.txt
      done
    done
  done
done
echo
python3 summarize_rm.py results.txt results_rm.txt
