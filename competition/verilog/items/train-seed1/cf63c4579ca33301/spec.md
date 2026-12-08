Write a synthesizable Verilog module named `logic_6e2e84`.

Ports:
- input  [7:0]  lhs
- input  [7:0]  rhs
- output [7:0]  out
- output        ovf

Behaviour (purely combinational): `out` = `lhs` + `rhs`, where both operands and the result are unsigned. When the exact result does not fit in 8 bits, `out` takes the nearest representable value (0 or 255) instead of wrapping around. `ovf` is 1 exactly when the result was clamped, else 0. Example: lhs = 254, rhs = 3 gives out = 255.
