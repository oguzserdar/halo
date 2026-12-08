Write a synthesizable Verilog module named `cell_10351c`.

Ports:
- input  [6:0]  lhs
- input  [6:0]  rhs
- output [6:0]  out

A combinational two's-complement signed adder with clamping. Interpret `lhs` and `rhs` as two's-complement signed 7-bit values and drive `out` with lhs + rhs, limited to the range -64..63 (values outside the range become the closest end of it). Worked example: 62 + 5 -> 63.
