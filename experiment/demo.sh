#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# RV-Filter live demo, simulator part (used in the final presentation).
# Usage: cd experiment && bash demo.sh
# Each run is its own step: press Enter, explain, press Enter again.
cd "$(dirname "$0")" || exit 1
: "${RISCV:?set RISCV to the install prefix of Spike and pk}"
PK=$RISCV/riscv-none-elf/bin/pk
CFLAGS="-O2 -march=rv64gc_zicsr_zifencei -mabi=lp64d"
R=data/rules_1000.txt; P=data/pkts_1000_nomatch.txt; E=data/exp_1000_nomatch.txt
Y='\033[1;33m'; G='\033[1;32m'; C='\033[1;36m'; N='\033[0m'

step() { echo; echo -e "${Y}=== $1 ===${N}"; [ -n "$2" ] && echo -e "${C}$2${N}"; read -r -p "(Enter) " _; }

# run <label> <binary> [K B]  -> one clean line
run() {
  out=$(spike $PK ./$2 $R $P $E ${3:-8} ${4:-32} | grep RESULT)
  ipp=$(sed -E 's/.*instr_per_pkt=([0-9.]+).*/\1/' <<<"$out")
  cor=$(sed -E 's/.*correct=([0-9]+\/[0-9]+).*/\1/' <<<"$out")
  [ -z "$BASE" ] && BASE=$ipp
  sp=$(awk -v b="$BASE" -v x="$ipp" 'BEGIN{printf "%.2f", b/x}')
  echo
  printf "  %-22s instr/pkt = %-8s correct = %-12s speedup = ${G}%sx${N}\n" "$1" "$ipp" "$cor" "$sp"
}

clear
echo "Building the 3 filter versions + unit test ..."
riscv-none-elf-gcc $CFLAGS -o demo_base filter.c || exit 1
riscv-none-elf-gcc $CFLAGS -DCUSTOM -o demo_custom filter.c || exit 1
riscv-none-elf-gcc $CFLAGS -DRULEMATCH -o demo_rm filter.c || exit 1
riscv-none-elf-gcc $CFLAGS -o demo_test test_insn.c || exit 1
echo "ok"

step "1) Unit test on Spike" "12 boundary cases for the new instructions"
spike $PK ./demo_test

step "2) Spike log: the CPU executes our 4 opcodes" "address  (machine code)  instruction"
for i in ipmatch inrange; do
  spike -l $PK ./demo_test 2>&1 >/dev/null | grep -m 1 -E "core.*$i" | sed 's/^core *0: *//'
done
for i in ruleload rulematch; do
  spike -l $PK ./demo_rm data/rules_10.txt data/pkts_10_early.txt data/exp_10_early.txt 8 32 2>&1 >/dev/null | grep -m 1 -E "core.*$i" | sed 's/^core *0: *//'
done

echo; echo -e "${C}Workload for all runs below: 1000 rules, 10,000 packets, none match (every rule is checked)${N}"

step "3) Baseline" "plain C, no custom instructions"
run "baseline" demo_base

step "4) Step 1: ipmatch + inrange" "each rule check gets cheaper, the loop stays"
run "ipmatch/inrange" demo_custom

step "5) Step 2: rulematch, K=8, B=32" "8 rules per instruction, packets in bursts of 32"
run "rulematch K=8  B=32" demo_rm 8 32

step "6) rulematch, K=8, B=1" "no bursts: the table is reloaded for every packet"
run "rulematch K=8  B=1" demo_rm 8 1

step "7) rulematch, K=16, B=256" "bigger table, bigger bursts"
run "rulematch K=16 B=256" demo_rm 16 256

echo; echo -e "${Y}=== Simulator part done. Next: board/pi_demo.sh on the RISC-V board ===${N}"
