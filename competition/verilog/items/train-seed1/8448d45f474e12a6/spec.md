Write a synthesizable Verilog module named `core_966259`.

Ports:
- input  [5:0]  lhs
- input  [5:0]  rhs
- output [5:0]  out
- output        ovf

Compute `lhs` - `rhs` on 6-bit unsigned numbers with saturation: a result above 63 is clamped to 63 and a result below 0 is clamped to 0; otherwise it is exact. `ovf` is 1 exactly when the result was clamped, else 0. No clock. For example, lhs = 3 and rhs = 7 produce out = 0.
