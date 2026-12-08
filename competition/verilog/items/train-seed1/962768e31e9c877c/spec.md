Write a synthesizable Verilog module named `engine_367dc0`.

Ports:
- input  [2:0]  a
- input  [2:0]  b
- output        f_lt
- output        f_gt

Behaviour (purely combinational): compare `a` and `b` as two's-complement signed 3-bit numbers. `f_lt` is 1 exactly when a is less than b. `f_gt` is 1 exactly when a is greater than b. Example: a = 3'b101, b = 3'b011 (-3 and 3) gives f_lt = 1, f_gt = 0.
