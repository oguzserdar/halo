Write a synthesizable Verilog module named `engine_4d8b0e`.

Ports:
- input  [6:0]  lhs
- input  [6:0]  rhs
- output        lt
- output        le
- output        gt

Behaviour (purely combinational): compare `lhs` and `rhs` as two's-complement signed 7-bit numbers. `lt` is 1 exactly when lhs is less than rhs. `le` is 1 exactly when lhs is less than or equal to rhs. `gt` is 1 exactly when lhs is greater than rhs. Example: lhs = 7'b1001111, rhs = 7'b0001111 (-49 and 15) gives lt = 1, le = 1, gt = 0.
