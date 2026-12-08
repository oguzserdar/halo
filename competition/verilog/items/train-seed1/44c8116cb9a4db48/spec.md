Write a synthesizable Verilog module named `block_27de31`.

Ports:
- input  [6:0]  lhs
- input  [6:0]  rhs
- output        eq
- output        lt
- output        ge

Behaviour (purely combinational): compare `lhs` and `rhs` as two's-complement signed 7-bit numbers. `eq` is 1 exactly when lhs is equal to rhs. `lt` is 1 exactly when lhs is less than rhs. `ge` is 1 exactly when lhs is greater than or equal to rhs. Example: lhs = 7'b1010000, rhs = 7'b0011010 (-48 and 26) gives eq = 0, lt = 1, ge = 0.
