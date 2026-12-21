# RV-Filter

**Accelerating firewall packet classification with custom RISC-V instructions**

RV-Filter adds four custom instructions to the [Spike](https://github.com/riscv-software-src/riscv-isa-sim)
RISC-V ISA simulator and uses them in a 5-tuple, first-match firewall filter:

| Instruction | What it does |
|---|---|
| `ipmatch`   | masked IP prefix match in one instruction |
| `inrange`   | checks the source and destination port ranges at once |
| `ruleload`  | writes a rule into a small rule table inside the core |
| `rulematch` | compares a packet with every rule in that table and returns the first match (a tiny TCAM) |

Instruction counts come from Spike; the baseline was also measured on a real RISC-V
board (Orange Pi RV2, SpacemiT X60) to turn instruction counts into time.

> **Research prototype, not a firewall.** RV-Filter measures how fast packets can be
> *classified* with new instructions on a simulated RISC-V core. It does not read
> packets from a network, take actions, track connections, or handle IPv6, and the
> custom instructions do not exist in any real chip. Do not use it to protect a
> network; use a production firewall (nftables, eBPF/XDP, DPDK ACL) for that.

This repository holds everything needed to repeat the study: the Spike patch, the
filter, the workload generator and data, all raw results, the environment of both
machines, and the report.

## Results in short

1000 rules, packets that match no rule (worst case), instructions per packet on Spike:

| Version | Instr./packet | Speedup | Estimated time on the board |
|---|---:|---:|---:|
| Baseline (plain C) | 7383.5 | 1.00x | 3.24 µs (measured) |
| `ipmatch` + `inrange` | 6309.7 | 1.17x | 2.77 µs |
| `rulematch`, K = 8, B = 32 | 1198.2 | 6.16x | 0.53 µs |
| `rulematch`, K = 16, B = 256 | 544.1 | 13.57x | |

* Per-field instructions stop at about 1.2x: the loop over the rules stays.
* `rulematch` removes that loop, but only pays off when packets are processed in
  bursts (B); with B = 1 the table reload cancels the gain (about 1.1x).
* On the board, instruction counts match Spike within 0.2 % for these runs.
* All 1.44 million classifications match an independent reference classifier.

K is the number of rules in the table (hardware cost), B the number of packets per
burst (latency). Times for the custom versions are estimates (Spike count × board
CPI ÷ 1.8 GHz, one cycle per new instruction). Full details:
[`docs/RV-Filter-Report.pdf`](docs/RV-Filter-Report.pdf).

## Repository layout

```
spike/spike_rvfilter.patch   the Spike change (apply to Spike commit 7df94dc0)
experiment/                  run everything from here
  filter.c                   the filter: baseline / custom / rulematch / board builds
  test_insn.c                unit test, 12 boundary cases for ipmatch and inrange
  hello.c                    toolchain and instret smoke test
  gen_workload.py            workload generator and NumPy reference classifier
  data/                      rules, packets and expected results (+ MD5SUMS)
  run_all.sh                 Spike: baseline + custom, 9 configurations
  run_rm.sh                  Spike: rulematch, 9 configurations x K{4,8,16} x B{1,32,256}
  summarize*.py              tables and CSV files
  demo.sh                    step-by-step demo used in the presentation
board/                       real-hardware measurement (run_board.sh, summary, demo)
results/spike/               published Spike results (raw RESULT lines, CSV, log excerpt)
results/board/               published board results
system_info/                 host and board: CPU, OS, compilers, versions
reproduction/                independent re-run of the simulator part
docs/                        report, presentation, LaTeX sources and figure script
third_party/                 ClassBench rule file (Apache-2.0) and Spike's license
```

## Environment used

| | Host (simulation) | Board (real hardware) |
|---|---|---|
| Machine | Intel Core i7-13700H, 16 GB | Orange Pi RV2, 8 × SpacemiT X60 (RV64GCV), 8 GB |
| OS | Fedora Linux 43, kernel 7.3.6 | Armbian 26.11 (Debian 13), kernel 6.18.50 |
| Compiler | xPack riscv-none-elf-gcc 14.2.0-3 | GCC 14.2.0 (native) |
| Tools | Spike 1.1.1-dev `7df94dc0`, riscv-pk `9c61d298` | perf 6.12, governor `performance`, 1.8 GHz |
| Python | 3.14, NumPy 2.3.5, Scapy 2.8.0, Matplotlib 3.11 | Python 3 (summary only) |

Full details are in [`system_info/`](system_info/). Any x86-64 Linux machine works as
the host; the instruction counts do not depend on it.

## Reproducing the simulator results

### 0. Get this repository

```bash
git clone https://github.com/borakani/riscv-packet-classification-isa.git
cd riscv-packet-classification-isa
```

### 1. Toolchain, Spike and pk

Requirements: a C++20 compiler, `make`, `dtc` (device-tree-compiler), Python 3 with
NumPy (Scapy and Matplotlib are optional).

```bash
export RISCV=$HOME/riscv
export PATH=$RISCV/bin:$PATH

# RISC-V cross compiler: download xPack riscv-none-elf-gcc 14.2.0-3 from
#   https://github.com/xpack-dev-tools/riscv-none-elf-gcc-xpack/releases/tag/v14.2.0-3
# unpack it and add its bin/ directory to PATH.

# Spike with the RV-Filter instructions
git clone https://github.com/riscv-software-src/riscv-isa-sim.git
cd riscv-isa-sim
git checkout 7df94dc089650d157b48cfb2f6bf935166fc6124
git submodule update --init --recursive
git apply /path/to/riscv-packet-classification-isa/spike/spike_rvfilter.patch
mkdir build && cd build
../configure --prefix=$RISCV
make -j"$(nproc)" && make install
cd ../..

# Proxy kernel
git clone https://github.com/riscv-software-src/riscv-pk.git
cd riscv-pk
git checkout 9c61d29846d8521d9487a57739330f9682d5b542
mkdir build && cd build
../configure --prefix=$RISCV --host=riscv-none-elf --with-arch=rv64gc_zicsr_zifencei
make && make install
```

### 2. Check the new instructions

```bash
cd experiment
riscv-none-elf-gcc -O2 -march=rv64gc_zicsr_zifencei -mabi=lp64d -o test_insn test_insn.c
spike $RISCV/riscv-none-elf/bin/pk ./test_insn          # ends with "12/12 tests passed"
spike -l $RISCV/riscv-none-elf/bin/pk ./test_insn 2>&1 >/dev/null | grep -m1 ipmatch
```

### 3. Workload (optional, the data is already in `experiment/data/`)

```bash
python3 gen_workload.py ../third_party/neurocuts/fw1_10k --out data_regen --seed 42
(cd data_regen && md5sum -c ../data/MD5SUMS)            # every file: OK
```

The generator is deterministic, so the `.txt` files are bit-identical on any machine.
It also writes `.pcap` copies of the packets with Scapy, for inspection only (use
`--no-pcap` to skip them).

### 4. Run

```bash
./run_all.sh     # 18 runs  -> results.txt, results.csv, speedup.png
./run_rm.sh      # 81 runs  -> results_rm.txt, results_rm.csv
```

Both took about 20 seconds together on a 2-core machine. Every run checks each
packet against the expected answer (`correct=10000/10000`). With the same cross
compiler, the instruction counts equal those in `results/spike/` to the last digit;
see [`reproduction/`](reproduction/) for an independent re-run.

## Board measurements

On a RISC-V Linux board, put these files into one folder: `experiment/filter.c`,
`experiment/data/`, the files in `board/`, and `results/spike/results.txt` and
`results_rm.txt`. Set the CPU frequency governor to `performance`, then:

```bash
./run_board.sh       # 9 configurations x 5 repetitions -> results_board.txt, results_board.csv
```

`run_board.sh` builds `gcc -O2 -DBOARD filter.c`, pins every run to core 5 with
`taskset`, counts user-mode instructions and cycles with `perf_event_open`, and
measures time with `CLOCK_MONOTONIC`. `summarize_board.py` reports medians and the
time estimates; set `F_GHZ` in it for a board with another clock.

A real chip does not know the new opcodes:

```bash
gcc -O2 -DBOARD -DCUSTOM -o filter_custom_board filter.c
./filter_custom_board data/rules_1000.txt data/pkts_1000_nomatch.txt data/exp_1000_nomatch.txt
# Illegal instruction (SIGILL)
```

## `filter.c` build options

| Flags | Build | Classification |
|---|---|---|
| (none) | baseline | five field checks per rule in plain C |
| `-DCUSTOM` | custom | `ipmatch` for both IPs, `inrange` for both ports |
| `-DRULEMATCH` | rulematch | `ruleload` / `rulematch`; arguments `K B` (default 8 32) |
| `-DBOARD` | any of the above | perf counters and a clock instead of the `instret` CSR |

Usage: `filter <rules.txt> <pkts.txt> <exp.txt> [K B]`. Only the classification loop
is measured. On non-RISC-V hosts the custom instructions fall back to C, which is
useful for testing the program logic.

## Notes and limitations

* **The counts belong to this exact program.** The compiler's code for the measured
  loop depends on all of `main()`. Even changes outside the loop (for example extra
  input checks) changed the loop's block layout and the counts in our tests
  (`rulematch` K=8 B=32: 952 instead of 1198 instructions per packet). Keep
  `filter.c`'s logic unchanged when reproducing.
* **Input files are trusted.** `filter.c` is a measurement tool, not a hardened
  parser: it does not validate field ranges (for example a prefix length above 32)
  or check allocation failures. Use it only with files from `gen_workload.py`.
* **Spike patch.** The rule table is one global array in the simulator, shared by
  all harts and not saved or restored; this is enough for single-hart runs. The
  instructions occupy the custom-0 opcode, so they conflict with Spike extensions
  that also use custom-0 (such as the example RoCC accelerator).
* **Time is estimated.** Area, power and latency of `rulematch` were not measured;
  see the report for the assumptions.

## Report and presentation

* [`docs/RV-Filter-Report.pdf`](docs/RV-Filter-Report.pdf): full report with the
  method, setup, results, limitations and artifact description (LaTeX source in
  `docs/latex/`; it needs the IEEEtran class, which is in TeX Live's `ieeetran`
  package or on CTAN, and `make_figs.py` redraws the two figures).
* [`docs/RV-Filter-Presentation.pdf`](docs/RV-Filter-Presentation.pdf): final
  presentation.

## Citation

See [`CITATION.cff`](CITATION.cff).

## License

MIT, see [`LICENSE`](LICENSE). The ClassBench rule file and the data derived from it
are under Apache-2.0, and the Spike patch is under Spike's BSD-3-Clause license; see
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

This work was done as a course project in the Department of Computer Engineering,
Ankara Yıldırım Beyazıt University.
