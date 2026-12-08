Write a synthesizable Verilog module named `block_e94f9e`.

Ports:
- input  [5:0]  x
- input  [5:0]  y
- output        lt
- output        le
- output        ge

Combinational logic only. Interpret `x` and `y` as unsigned integers of 6 bits and drive the relation flags: `lt` is 1 exactly when x is less than y. `le` is 1 exactly when x is less than or equal to y. `ge` is 1 exactly when x is greater than or equal to y. Worked example: x = 6'b110111 = 55, y = 6'b010000 = 16 -> lt = 0, le = 0, ge = 1.
