Write a synthesizable Verilog module named `engine_69434e`.

Ports:
- input  [2:0]  x
- input  [2:0]  y
- output        is_ne
- output        is_gt

Behaviour (purely combinational): compare `x` and `y` as two's-complement signed 3-bit numbers. `is_ne` is 1 exactly when x is not equal to y. `is_gt` is 1 exactly when x is greater than y. Example: x = 3'b110, y = 3'b010 (-2 and 2) gives is_ne = 1, is_gt = 0.
