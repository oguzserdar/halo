Write a synthesizable Verilog module named `engine_b08eec`.

Ports:
- input  [2:0]  x
- input  [2:0]  y
- output        is_ne
- output        is_le
- output        is_gt

Both inputs are 3-bit unsigned values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `is_ne` is 1 exactly when x is not equal to y. `is_le` is 1 exactly when x is less than or equal to y. `is_gt` is 1 exactly when x is greater than y. For instance, x = 3'b101 (5) and y = 3'b011 (3) produce is_ne = 1, is_le = 0, is_gt = 1.
