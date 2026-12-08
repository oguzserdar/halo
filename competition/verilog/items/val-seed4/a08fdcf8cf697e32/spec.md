Write a synthesizable Verilog module named `unit_e70e07`.

Ports:
- input  [11:0] x
- output [3:0]  r

Behaviour (purely combinational): `x` is a two's-complement signed number (-2048 to 2047). The quotient rounds toward zero and the remainder takes the sign of `x` (or is 0), so `x` = quotient * 5 + remainder; results are driven in two's complement. `r` is the remainder of `x` divided by 5. Example: x = 12'd3506 (-590) gives r = 0.
