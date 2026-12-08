Write a synthesizable Verilog module named `engine_d6a69c`.

Ports:
- input  [3:0]  p
- input  [3:0]  q
- output        differ
- output        less

Combinational logic only. Interpret `p` and `q` as unsigned integers of 4 bits and drive the relation flags: `differ` is 1 exactly when p is not equal to q. `less` is 1 exactly when p is less than q. Worked example: p = 4'b0101 = 5, q = 4'b1110 = 14 -> differ = 1, less = 1.
