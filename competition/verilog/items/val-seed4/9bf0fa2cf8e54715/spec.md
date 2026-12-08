Write a synthesizable Verilog module named `stage_7a25fb`.

Ports:
- input  [7:0]  a
- output [2:0]  m

Behaviour (purely combinational): `a` is a two's-complement signed number (-128 to 127). The quotient rounds toward zero and the remainder takes the sign of `a` (or is 0), so `a` = quotient * 3 + remainder; results are driven in two's complement. `m` is the remainder of `a` divided by 3. Example: a = 8'd225 (-31) gives m = -1.
