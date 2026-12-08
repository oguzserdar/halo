Write a synthesizable Verilog module named `engine_b01768`.

Ports:
- input  [3:0]  x
- input  [3:0]  y
- output        le
- output        gt

Behaviour (purely combinational): compare `x` and `y` as unsigned 4-bit numbers. `le` is 1 exactly when x is less than or equal to y. `gt` is 1 exactly when x is greater than y. Example: x = 4'b1000, y = 4'b0010 (8 and 2) gives le = 0, gt = 1.
