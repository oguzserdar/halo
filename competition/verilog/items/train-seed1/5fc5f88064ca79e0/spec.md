Write a synthesizable Verilog module named `engine_0a9952`.

Ports:
- input  [4:0]  a
- input  [4:0]  b
- output        is_eq
- output        is_ne
- output        is_le

Behaviour (purely combinational): compare `a` and `b` as two's-complement signed 5-bit numbers. `is_eq` is 1 exactly when a is equal to b. `is_ne` is 1 exactly when a is not equal to b. `is_le` is 1 exactly when a is less than or equal to b. Example: a = 5'b00000, b = 5'b10011 (0 and -13) gives is_eq = 0, is_ne = 1, is_le = 0.
