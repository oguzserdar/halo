Write a synthesizable Verilog module named `cell_8f180b`.

Ports:
- input  [11:0] a
- output [8:0]  y
- output [4:0]  m

There is no clock; the outputs follow the input combinationally. `a` is a two's-complement signed number (-2048 to 2047). The quotient rounds toward zero and the remainder takes the sign of `a` (or is 0), so `a` = quotient * 14 + remainder; results are driven in two's complement. Drive the outputs so that `y` is the quotient and `m` the remainder of `a` divided by 14. For instance, when a is 12'd2929 (-1167), y = -83 and m = -5.
