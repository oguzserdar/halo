Write a synthesizable Verilog module named `stage_c63b8f`.

Ports:
- input  [7:0]  lhs
- input  [7:0]  rhs
- output [7:0]  out
- output        ovf

A combinational two's-complement signed subtractor with clamping. Interpret `lhs` and `rhs` as two's-complement signed 8-bit values and drive `out` with lhs - rhs, limited to the range -128..127 (values outside the range become the closest end of it). `ovf` is 1 exactly when the result was clamped, else 0. Worked example: -127 - 5 -> -128.
