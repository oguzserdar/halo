Write a synthesizable Verilog module named `engine_c1b26e`.

Ports:
- input  [8:0]  a
- output [5:0]  y

Behaviour (purely combinational): `a` is a two's-complement signed number (-256 to 255). The quotient rounds toward zero and the remainder takes the sign of `a` (or is 0), so `a` = quotient * 9 + remainder; results are driven in two's complement. `y` is the quotient of `a` divided by 9. Example: a = 9'd436 (-76) gives y = -8.
