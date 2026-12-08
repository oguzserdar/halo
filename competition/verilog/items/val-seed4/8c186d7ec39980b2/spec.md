Write a synthesizable Verilog module named `core_1618fe`.

Ports:
- input  [8:0]  a
- output [5:0]  y
- output [4:0]  m

Combinational logic only. `y` is the quotient and `m` the remainder of `a` divided by 11, where `a` is a two's-complement signed number (-256 to 255). The quotient rounds toward zero and the remainder takes the sign of `a` (or is 0), so `a` = quotient * 11 + remainder; results are driven in two's complement. Worked example: a = 9'd280 (-232) -> y = -21 and m = -1.
