Write a synthesizable Verilog module named `cell_29c0ea`.

Ports:
- input  [13:0] din
- output [10:0] div

Combinational logic only. `div` is the quotient of `din` divided by 9, where `din` is a two's-complement signed number (-8192 to 8191). The quotient rounds toward zero and the remainder takes the sign of `din` (or is 0), so `din` = quotient * 9 + remainder; results are driven in two's complement. Worked example: din = 14'd10520 (-5864) -> div = -651.
