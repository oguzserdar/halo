Write a synthesizable Verilog module named `core_723d6b`.

Ports:
- input  [3:0]  lhs
- input  [3:0]  rhs
- output        eq
- output        le
- output        gt

Both inputs are 4-bit two's-complement signed values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `eq` is 1 exactly when lhs is equal to rhs. `le` is 1 exactly when lhs is less than or equal to rhs. `gt` is 1 exactly when lhs is greater than rhs. For instance, lhs = 4'b1000 (-8) and rhs = 4'b0110 (6) produce eq = 0, le = 1, gt = 0.
