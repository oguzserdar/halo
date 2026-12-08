Write a synthesizable Verilog module named `cell_518ff6`.

Ports:
- input  [6:0]  din
- output [4:0]  div

Behaviour (purely combinational): `din` is a two's-complement signed number (-64 to 63). The quotient rounds toward zero and the remainder takes the sign of `din` (or is 0), so `din` = quotient * 6 + remainder; results are driven in two's complement. `div` is the quotient of `din` divided by 6. Example: din = 7'd123 (-5) gives div = 0.
