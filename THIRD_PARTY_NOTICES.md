# Third-party material

Everything in this repository is licensed under the MIT license (see `LICENSE`),
except for the parts listed here.

## ClassBench rule set `fw1_10k` (Apache License 2.0)

* File: `third_party/neurocuts/fw1_10k`, unmodified.
* Source: the NeuroCuts repository, <https://github.com/neurocuts/neurocuts>,
  file `classbench/fw1_10k`, commit `09abcf20c0b7b18893585d3b82c66b97f9936b54`.
  MD5 `ec35b225e2e575e01578e0bb0716ccc3`.
* License: Apache License 2.0, copy in `third_party/neurocuts/LICENSE`.
* Derived files: `experiment/data/rules_10.txt`, `rules_100.txt` and
  `rules_1000.txt` contain the first 10, 100 and 1000 rules of this file,
  converted to a numeric format by `experiment/gen_workload.py`. The packet and
  expected-result files in `experiment/data/` were generated from these rules.
  These derived files are distributed under the Apache License 2.0 as well.
* The rule set was generated with ClassBench: D. E. Taylor and J. S. Turner,
  "ClassBench: A packet classification benchmark," IEEE INFOCOM 2005.

## Spike patch (BSD 3-Clause)

* File: `spike/spike_rvfilter.patch`, a change to the Spike RISC-V ISA
  simulator, <https://github.com/riscv-software-src/riscv-isa-sim>.
* The patch contains lines of Spike's source as context and adds new files.
  It is distributed under Spike's license, the BSD 3-Clause license of the
  Regents of the University of California; copy in `third_party/spike/LICENSE`.
* Spike itself is not included; it is downloaded and built as described in
  `README.md`. The same holds for riscv-pk and the RISC-V GCC toolchain.

## Fonts in the presentation

`docs/RV-Filter-Presentation.pdf` embeds subsets of IBM Plex Sans and
JetBrains Mono, both under the SIL Open Font License 1.1.
