Write a synthesizable Verilog module named `logic_bf35e9`.

Ports:
- input  [13:0] x
- output [4:0]  r

Combinational logic only. `r` is the remainder of `x` divided by 11, where `x` is a two's-complement signed number (-8192 to 8191). The quotient rounds toward zero and the remainder takes the sign of `x` (or is 0), so `x` = quotient * 11 + remainder; results are driven in two's complement. Worked example: x = 14'd12422 (-3962) -> r = -2.
