#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# RV-Filter: measure the baseline natively on a RISC-V Linux board,
# 9 configurations x 5 repetitions, pinned to one core (results_board.txt).
# Expects filter.c, data/, results.txt and results_rm.txt in this folder
# (see README.md, "Board measurements").
set -euo pipefail
cd "$(dirname "$0")"
gcc -O2 -DBOARD -o filter_board filter.c
PIN=""; command -v taskset >/dev/null && PIN="taskset -c 5"
: > results_board.txt
for n in 10 100 1000; do
  for s in early late nomatch; do
    for rep in 1 2 3 4 5; do
      line=$($PIN ./filter_board data/rules_$n.txt data/pkts_${n}_$s.txt data/exp_${n}_$s.txt | grep RESULT)
      echo "$line scenario=$s rep=$rep" | tee -a results_board.txt
    done
  done
done
echo
python3 summarize_board.py results_board.txt results.txt results_rm.txt
