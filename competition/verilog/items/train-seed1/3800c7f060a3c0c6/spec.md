Write a synthesizable Verilog module named `stage_c15b9a`.

Ports:
- input  [3:0]  a
- input  [3:0]  b
- output        is_ne
- output        is_le
- output        is_gt

Behaviour (purely combinational): compare `a` and `b` as unsigned 4-bit numbers. `is_ne` is 1 exactly when a is not equal to b. `is_le` is 1 exactly when a is less than or equal to b. `is_gt` is 1 exactly when a is greater than b. Example: a = 4'b1010, b = 4'b0101 (10 and 5) gives is_ne = 1, is_le = 0, is_gt = 1.
