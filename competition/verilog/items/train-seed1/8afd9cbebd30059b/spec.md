Write a synthesizable Verilog module named `unit_a0830f`.

Ports:
- input  [3:0]  lhs
- input  [3:0]  rhs
- output [3:0]  out
- output        ovf

A combinational unsigned adder with clamping. Interpret `lhs` and `rhs` as unsigned 4-bit values and drive `out` with lhs + rhs, limited to the range 0..15 (values outside the range become the closest end of it). `ovf` is 1 exactly when the result was clamped, else 0. Worked example: 14 + 3 -> 15.
