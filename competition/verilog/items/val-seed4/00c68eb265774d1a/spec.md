Write a synthesizable Verilog module named `path_4e47fd`.

Ports:
- input  [5:0]  dividend
- output [2:0]  quot
- output [4:0]  rem

Behaviour (purely combinational): `dividend` is a two's-complement signed number (-32 to 31). The quotient rounds toward zero and the remainder takes the sign of `dividend` (or is 0), so `dividend` = quotient * 10 + remainder; results are driven in two's complement. `quot` is the quotient and `rem` the remainder of `dividend` divided by 10. Example: dividend = 6'd40 (-24) gives quot = -2 and rem = -4.
