Write a synthesizable Verilog module named `block_618f8f`.

Ports:
- input  [3:0]  p
- input  [3:0]  q
- output        f_ne
- output        f_lt
- output        f_ge

Both inputs are 4-bit two's-complement signed values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `f_ne` is 1 exactly when p is not equal to q. `f_lt` is 1 exactly when p is less than q. `f_ge` is 1 exactly when p is greater than or equal to q. For instance, p = 4'b0101 (5) and q = 4'b1110 (-2) produce f_ne = 1, f_lt = 0, f_ge = 1.
