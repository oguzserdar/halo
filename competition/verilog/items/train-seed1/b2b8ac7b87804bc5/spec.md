Write a synthesizable Verilog module named `core_52a515`.

Ports:
- input  [6:0]  a
- input  [6:0]  b
- output        is_le
- output        is_gt
- output        is_ge

Behaviour (purely combinational): compare `a` and `b` as two's-complement signed 7-bit numbers. `is_le` is 1 exactly when a is less than or equal to b. `is_gt` is 1 exactly when a is greater than b. `is_ge` is 1 exactly when a is greater than or equal to b. Example: a = 7'b1010011, b = 7'b0111001 (-45 and 57) gives is_le = 1, is_gt = 0, is_ge = 0.
