Write a synthesizable Verilog module named `stage_a01ceb`.

Ports:
- input  [9:0]  a
- output [4:0]  m

Behaviour (purely combinational): `a` is a two's-complement signed number (-512 to 511). The quotient rounds toward zero and the remainder takes the sign of `a` (or is 0), so `a` = quotient * 9 + remainder; results are driven in two's complement. `m` is the remainder of `a` divided by 9. Example: a = 10'd516 (-508) gives m = -4.
