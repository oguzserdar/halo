Write a synthesizable Verilog module named `block_81ac41`.

Ports:
- input  [7:0]  a
- input  [7:0]  b
- output        f_eq
- output        f_le
- output        f_ge

Both inputs are 8-bit two's-complement signed values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `f_eq` is 1 exactly when a is equal to b. `f_le` is 1 exactly when a is less than or equal to b. `f_ge` is 1 exactly when a is greater than or equal to b. For instance, a = 8'b10110001 (-79) and b = 8'b01100111 (103) produce f_eq = 0, f_le = 1, f_ge = 0.
