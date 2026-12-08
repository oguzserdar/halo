Write a synthesizable Verilog module named `block_116bfd`.

Ports:
- input  [7:0]  lhs
- input  [7:0]  rhs
- output [7:0]  out

Behaviour (purely combinational): `out` = `lhs` + `rhs`, where both operands and the result are unsigned. When the exact result does not fit in 8 bits, `out` takes the nearest representable value (0 or 255) instead of wrapping around. Example: lhs = 254, rhs = 3 gives out = 255.
