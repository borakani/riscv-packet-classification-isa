# Spike patch

`spike_rvfilter.patch` adds the four RV-Filter instructions to Spike at commit
`7df94dc089650d157b48cfb2f6bf935166fc6124`:

```bash
git checkout 7df94dc089650d157b48cfb2f6bf935166fc6124
git submodule update --init --recursive
git apply spike_rvfilter.patch
```

| File | Change |
|---|---|
| `riscv/encoding.h` | match/mask values and `DECLARE_INSN` entries |
| `riscv/riscv.mk.in` | adds the instructions and `rvfilter_state.cc` to the build |
| `disasm/disasm.cc` | names for the execution log (`spike -l`) |
| `riscv/insns/ipmatch.h`, `inrange.h`, `ruleload.h`, `rulematch.h` | behaviour of each instruction (new) |
| `riscv/rvfilter_state.cc` | the rule table: 64 entries of 4 x 64 bits and a valid mask (new) |

Encoding: custom-0 opcode (`0001011`), R-type, `funct7` = 0, mask `0xfe00707f`;
`funct3` 000 `ipmatch`, 001 `inrange`, 010 `ruleload`, 011 `rulematch`.

The patch is distributed under Spike's BSD 3-Clause license
(`../third_party/spike/LICENSE`).
