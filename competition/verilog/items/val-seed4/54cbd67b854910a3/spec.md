Write a synthesizable Verilog module named `core_da63be`.

Ports:
- input  [13:0] x
- output [10:0] q

Combinational logic only. `q` is the quotient of `x` divided by 10, where `x` is a two's-complement signed number (-8192 to 8191). The quotient rounds toward zero and the remainder takes the sign of `x` (or is 0), so `x` = quotient * 10 + remainder; results are driven in two's complement. Worked example: x = 14'd11082 (-5302) -> q = -530.
