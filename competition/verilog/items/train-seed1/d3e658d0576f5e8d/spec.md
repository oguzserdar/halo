Write a synthesizable Verilog module named `path_4c9eb0`.

Ports:
- input  [5:0]  a
- input  [5:0]  b
- output        eq
- output        le
- output        ge

Combinational logic only. Interpret `a` and `b` as two's-complement signed integers of 6 bits and drive the relation flags: `eq` is 1 exactly when a is equal to b. `le` is 1 exactly when a is less than or equal to b. `ge` is 1 exactly when a is greater than or equal to b. Worked example: a = 6'b101001 = -23, b = 6'b011100 = 28 -> eq = 0, le = 1, ge = 0.
