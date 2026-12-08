Write a synthesizable Verilog module named `logic_0188f7`.

Ports:
- input  [6:0]  x
- output [4:0]  r

Behaviour (purely combinational): `x` is a two's-complement signed number (-64 to 63). The quotient rounds toward zero and the remainder takes the sign of `x` (or is 0), so `x` = quotient * 12 + remainder; results are driven in two's complement. `r` is the remainder of `x` divided by 12. Example: x = 7'd109 (-19) gives r = -7.
