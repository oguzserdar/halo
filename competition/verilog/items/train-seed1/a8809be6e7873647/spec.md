Write a synthesizable Verilog module named `unit_ed565f`.

Ports:
- input  [6:0]  a
- input  [6:0]  b
- output        is_ne
- output        is_le
- output        is_gt

Behaviour (purely combinational): compare `a` and `b` as unsigned 7-bit numbers. `is_ne` is 1 exactly when a is not equal to b. `is_le` is 1 exactly when a is less than or equal to b. `is_gt` is 1 exactly when a is greater than b. Example: a = 7'b1010000, b = 7'b0111000 (80 and 56) gives is_ne = 1, is_le = 0, is_gt = 1.
