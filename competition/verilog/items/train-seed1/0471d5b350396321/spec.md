Write a synthesizable Verilog module named `block_2db94f`.

Ports:
- input  [3:0]  x
- input  [3:0]  y
- output        gt
- output        ge

Behaviour (purely combinational): compare `x` and `y` as unsigned 4-bit numbers. `gt` is 1 exactly when x is greater than y. `ge` is 1 exactly when x is greater than or equal to y. Example: x = 4'b1000, y = 4'b0100 (8 and 4) gives gt = 1, ge = 1.
