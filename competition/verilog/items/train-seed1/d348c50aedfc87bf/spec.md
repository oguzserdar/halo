Write a synthesizable Verilog module named `unit_cade73`.

Ports:
- input  [5:0]  p
- input  [5:0]  q
- output        f_ne
- output        f_lt

Combinational logic only. Interpret `p` and `q` as two's-complement signed integers of 6 bits and drive the relation flags: `f_ne` is 1 exactly when p is not equal to q. `f_lt` is 1 exactly when p is less than q. Worked example: p = 6'b011011 = 27, q = 6'b101101 = -19 -> f_ne = 1, f_lt = 0.
