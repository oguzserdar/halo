Write a synthesizable Verilog module named `block_cf0c99`.

Ports:
- input  [3:0]  x
- input  [3:0]  y
- output        f_le
- output        f_ge

Behaviour (purely combinational): compare `x` and `y` as two's-complement signed 4-bit numbers. `f_le` is 1 exactly when x is less than or equal to y. `f_ge` is 1 exactly when x is greater than or equal to y. Example: x = 4'b1110, y = 4'b0101 (-2 and 5) gives f_le = 1, f_ge = 0.
