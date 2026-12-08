Write a synthesizable Verilog module named `core_534f3b`.

Ports:
- input  [5:0]  a
- input  [5:0]  b
- output        f_lt
- output        f_ge

Both inputs are 6-bit two's-complement signed values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `f_lt` is 1 exactly when a is less than b. `f_ge` is 1 exactly when a is greater than or equal to b. For instance, a = 6'b110001 (-15) and b = 6'b001100 (12) produce f_lt = 1, f_ge = 0.
