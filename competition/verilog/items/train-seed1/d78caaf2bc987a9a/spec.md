Write a synthesizable Verilog module named `block_e11d23`.

Ports:
- input  [5:0]  lhs
- input  [5:0]  rhs
- output        is_ne
- output        is_lt
- output        is_le

Behaviour (purely combinational): compare `lhs` and `rhs` as two's-complement signed 6-bit numbers. `is_ne` is 1 exactly when lhs is not equal to rhs. `is_lt` is 1 exactly when lhs is less than rhs. `is_le` is 1 exactly when lhs is less than or equal to rhs. Example: lhs = 6'b011001, rhs = 6'b100111 (25 and -25) gives is_ne = 1, is_lt = 0, is_le = 0.
