Write a synthesizable Verilog module named `path_c0dac5`.

Ports:
- input  [2:0]  a
- input  [2:0]  b
- output        ne
- output        le
- output        ge

Combinational logic only. Interpret `a` and `b` as two's-complement signed integers of 3 bits and drive the relation flags: `ne` is 1 exactly when a is not equal to b. `le` is 1 exactly when a is less than or equal to b. `ge` is 1 exactly when a is greater than or equal to b. Worked example: a = 3'b010 = 2, b = 3'b101 = -3 -> ne = 1, le = 0, ge = 1.
