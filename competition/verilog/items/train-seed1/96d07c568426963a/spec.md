Write a synthesizable Verilog module named `stage_ef39f0`.

Ports:
- input  [2:0]  lhs
- input  [2:0]  rhs
- output        is_ne
- output        is_lt

Both inputs are 3-bit unsigned values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `is_ne` is 1 exactly when lhs is not equal to rhs. `is_lt` is 1 exactly when lhs is less than rhs. For instance, lhs = 3'b100 (4) and rhs = 3'b010 (2) produce is_ne = 1, is_lt = 0.
