Write a synthesizable Verilog module named `logic_129a10`.

Ports:
- input  [5:0]  x
- input  [5:0]  y
- output        f_eq
- output        f_gt
- output        f_ge

Behaviour (purely combinational): compare `x` and `y` as unsigned 6-bit numbers. `f_eq` is 1 exactly when x is equal to y. `f_gt` is 1 exactly when x is greater than y. `f_ge` is 1 exactly when x is greater than or equal to y. Example: x = 6'b000100, y = 6'b110110 (4 and 54) gives f_eq = 0, f_gt = 0, f_ge = 0.
