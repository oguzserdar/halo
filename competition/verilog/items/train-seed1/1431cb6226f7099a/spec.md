Write a synthesizable Verilog module named `cell_01cc70`.

Ports:
- input  [2:0]  lhs
- input  [2:0]  rhs
- output        f_eq
- output        f_le
- output        f_ge

Both inputs are 3-bit two's-complement signed values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `f_eq` is 1 exactly when lhs is equal to rhs. `f_le` is 1 exactly when lhs is less than or equal to rhs. `f_ge` is 1 exactly when lhs is greater than or equal to rhs. For instance, lhs = 3'b110 (-2) and rhs = 3'b011 (3) produce f_eq = 0, f_le = 1, f_ge = 0.
