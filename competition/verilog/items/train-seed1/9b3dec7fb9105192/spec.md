Write a synthesizable Verilog module named `block_974737`.

Ports:
- input  [5:0]  p
- input  [5:0]  q
- output        f_ne
- output        f_le

Both inputs are 6-bit two's-complement signed values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `f_ne` is 1 exactly when p is not equal to q. `f_le` is 1 exactly when p is less than or equal to q. For instance, p = 6'b010101 (21) and q = 6'b110110 (-10) produce f_ne = 1, f_le = 0.
