Write a synthesizable Verilog module named `cell_1b55b7`.

Ports:
- input  [2:0]  x
- input  [2:0]  y
- output        is_lt
- output        is_le
- output        is_ge

Behaviour (purely combinational): compare `x` and `y` as two's-complement signed 3-bit numbers. `is_lt` is 1 exactly when x is less than y. `is_le` is 1 exactly when x is less than or equal to y. `is_ge` is 1 exactly when x is greater than or equal to y. Example: x = 3'b000, y = 3'b110 (0 and -2) gives is_lt = 0, is_le = 0, is_ge = 1.
