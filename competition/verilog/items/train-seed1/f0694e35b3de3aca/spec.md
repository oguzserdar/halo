Write a synthesizable Verilog module named `unit_e3fb75`.

Ports:
- input  [3:0]  a
- input  [3:0]  b
- output        lt
- output        le
- output        ge

Combinational logic only. Interpret `a` and `b` as unsigned integers of 4 bits and drive the relation flags: `lt` is 1 exactly when a is less than b. `le` is 1 exactly when a is less than or equal to b. `ge` is 1 exactly when a is greater than or equal to b. Worked example: a = 4'b0111 = 7, b = 4'b1000 = 8 -> lt = 1, le = 1, ge = 0.
