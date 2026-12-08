Write a synthesizable Verilog module named `core_139232`.

Ports:
- input  [4:0]  lhs
- input  [4:0]  rhs
- output [4:0]  out

Compute `lhs` - `rhs` on 5-bit unsigned numbers with saturation: a result above 31 is clamped to 31 and a result below 0 is clamped to 0; otherwise it is exact. No clock. For example, lhs = 3 and rhs = 7 produce out = 0.
