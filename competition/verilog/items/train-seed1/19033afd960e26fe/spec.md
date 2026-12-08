Write a synthesizable Verilog module named `engine_8bea2f`.

Ports:
- input  [3:0]  a
- input  [3:0]  b
- output        is_eq
- output        is_ne
- output        is_le

Combinational logic only. Interpret `a` and `b` as two's-complement signed integers of 4 bits and drive the relation flags: `is_eq` is 1 exactly when a is equal to b. `is_ne` is 1 exactly when a is not equal to b. `is_le` is 1 exactly when a is less than or equal to b. Worked example: a = 4'b0111 = 7, b = 4'b1010 = -6 -> is_eq = 0, is_ne = 1, is_le = 0.
