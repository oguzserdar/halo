Write a synthesizable Verilog module named `path_a06c79`.

Ports:
- input  [2:0]  x
- input  [2:0]  y
- output        is_lt
- output        is_gt

Behaviour (purely combinational): compare `x` and `y` as unsigned 3-bit numbers. `is_lt` is 1 exactly when x is less than y. `is_gt` is 1 exactly when x is greater than y. Example: x = 3'b110, y = 3'b001 (6 and 1) gives is_lt = 0, is_gt = 1.
