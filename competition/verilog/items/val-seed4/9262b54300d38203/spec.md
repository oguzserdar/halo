Write a synthesizable Verilog module named `core_adc905`.

Ports:
- input  [11:0] din
- output [8:0]  div
- output [4:0]  mod

Combinational logic only. `div` is the quotient and `mod` the remainder of `din` divided by 12, where `din` is a two's-complement signed number (-2048 to 2047). The quotient rounds toward zero and the remainder takes the sign of `din` (or is 0), so `din` = quotient * 12 + remainder; results are driven in two's complement. Worked example: din = 12'd3450 (-646) -> div = -53 and mod = -10.
