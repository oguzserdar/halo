Write a synthesizable Verilog module named `logic_dba431`.

Ports:
- input  [5:0]  lhs
- input  [5:0]  rhs
- output        is_le
- output        is_ge

Both inputs are 6-bit two's-complement signed values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `is_le` is 1 exactly when lhs is less than or equal to rhs. `is_ge` is 1 exactly when lhs is greater than or equal to rhs. For instance, lhs = 6'b111111 (-1) and rhs = 6'b010011 (19) produce is_le = 1, is_ge = 0.
