# Independent re-run

The simulator part of the study was repeated from this repository alone, on a
machine other than the one used for the study.

| | |
|---|---|
| Date (UTC) | 2026-12-21 |
| Machine | x86-64, Ubuntu 24.04.5 LTS, 2 cores |
| Compiler used to build Spike | g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| Cross compiler | xPack riscv-none-elf-gcc 14.2.0-3 (same as in the study) |
| Spike | commit `7df94dc0` + `spike/spike_rvfilter.patch` |
| riscv-pk | commit `9c61d298`, `--with-arch=rv64gc_zicsr_zifencei` |
| Python / NumPy | 3.13.18 / 2.5.3 |

## Results

1. **Workload.** `gen_workload.py ../third_party/neurocuts/fw1_10k --seed 42`
   produced all 21 `.txt` files bit-identical to `experiment/data`
   (`md5sum -c MD5SUMS`: all OK).
2. **Unit test.** `12/12 tests passed` (`test_insn.out`).
3. **Spike runs.** `run_all.sh` and `run_rm.sh`: 99 runs, all
   `correct=10000/10000`. The instruction counts equal the published ones
   (`results/spike/`) in **99 of 99** runs (`results.txt`, `results_rm.txt`
   in this folder).
4. **Time.** About 20 seconds for all 99 runs on two cores.

The check was done twice: first with the original archive handed in for the
course, then with this repository, whose comments and messages are in English.
Both gave the same result.

The board measurements were not repeated here; they need the board.
