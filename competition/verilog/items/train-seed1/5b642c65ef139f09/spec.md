Write a synthesizable Verilog module named `engine_8456c5`.

Ports:
- input  [6:0]  lhs
- input  [6:0]  rhs
- output [6:0]  out

Compute `lhs` + `rhs` on 7-bit unsigned numbers with saturation: a result above 127 is clamped to 127 and a result below 0 is clamped to 0; otherwise it is exact. No clock. For example, lhs = 126 and rhs = 3 produce out = 127.
