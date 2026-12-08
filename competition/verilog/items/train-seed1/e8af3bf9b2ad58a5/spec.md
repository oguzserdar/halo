Write a synthesizable Verilog module named `block_925cad`.

Ports:
- input  [2:0]  lhs
- input  [2:0]  rhs
- output        le
- output        gt
- output        ge

Both inputs are 3-bit unsigned values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `le` is 1 exactly when lhs is less than or equal to rhs. `gt` is 1 exactly when lhs is greater than rhs. `ge` is 1 exactly when lhs is greater than or equal to rhs. For instance, lhs = 3'b010 (2) and rhs = 3'b100 (4) produce le = 1, gt = 0, ge = 0.
