Write a synthesizable Verilog module named `core_934e52`.

Ports:
- input  [5:0]  lhs
- input  [5:0]  rhs
- output        lt
- output        le

Behaviour (purely combinational): compare `lhs` and `rhs` as unsigned 6-bit numbers. `lt` is 1 exactly when lhs is less than rhs. `le` is 1 exactly when lhs is less than or equal to rhs. Example: lhs = 6'b001111, rhs = 6'b101001 (15 and 41) gives lt = 1, le = 1.
