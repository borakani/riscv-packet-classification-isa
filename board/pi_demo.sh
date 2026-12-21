#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# RV-Filter live demo, board part (used in the final presentation).
# Usage: bash pi_demo.sh, in the folder prepared for run_board.sh
cd "$(dirname "$0")" || exit 1
[ -x filter_board ] || gcc -O2 -DBOARD -o filter_board filter.c
[ -x filter_custom_board ] || gcc -O2 -DBOARD -DCUSTOM -o filter_custom_board filter.c
R=data/rules_1000.txt; P=data/pkts_1000_nomatch.txt; E=data/exp_1000_nomatch.txt
Y='\033[1;33m'; G='\033[1;32m'; C='\033[1;36m'; RD='\033[1;31m'; N='\033[0m'
step() { echo; echo -e "${Y}=== $1 ===${N}"; [ -n "$2" ] && echo -e "${C}$2${N}"; read -r -p "(Enter) " _; }
get() { sed -E "s/.* $1=([^ ]+).*/\1/" <<<"$out"; }

clear
step "1) Which machine is this?" "real hardware, not a simulator"
echo "  architecture: $(uname -m)"
echo "  cores:        $(nproc)"

step "2) Baseline on the real chip" "same 1000 rules / 10,000 packets, one core, perf counters"
out=$(taskset -c 5 ./filter_board $R $P $E | grep RESULT)
echo
printf "  instr/pkt = %-8s (Spike: 7383.5)\n" "$(get instr_per_pkt)"
printf "  correct   = %s\n" "$(get correct)"
printf "  time/pkt  = ${G}%s ns${N}\n" "$(get ns_per_pkt)"
printf "  CPI       = %s\n" "$(get cpi)"

step "3) Custom build on the real chip" "this binary uses ipmatch / inrange"
{ ./filter_custom_board $R $P $E; } 2>/dev/null
rc=$?
echo
if [ $rc -eq 132 ]; then
  echo -e "  ${RD}Illegal instruction${N}  (exit code 132 = SIGILL: the chip does not know our opcode)"
else
  echo "  exit code: $rc"
fi
echo
