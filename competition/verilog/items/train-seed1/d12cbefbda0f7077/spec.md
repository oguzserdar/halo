Write a synthesizable Verilog module named `engine_c5f94f`.

Ports:
- input  [7:0]  x
- input  [7:0]  y
- output        differ
- output        less
- output        greater

Behaviour (purely combinational): compare `x` and `y` as two's-complement signed 8-bit numbers. `differ` is 1 exactly when x is not equal to y. `less` is 1 exactly when x is less than y. `greater` is 1 exactly when x is greater than y. Example: x = 8'b11010000, y = 8'b00010011 (-48 and 19) gives differ = 1, less = 1, greater = 0.
