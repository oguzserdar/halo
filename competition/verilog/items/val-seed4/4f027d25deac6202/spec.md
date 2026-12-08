Write a synthesizable Verilog module named `stage_1c3762`.

Ports:
- input  [5:0]  a
- output [3:0]  y
- output [3:0]  m

There is no clock; the outputs follow the input combinationally. `a` is a two's-complement signed number (-32 to 31). The quotient rounds toward zero and the remainder takes the sign of `a` (or is 0), so `a` = quotient * 7 + remainder; results are driven in two's complement. Drive the outputs so that `y` is the quotient and `m` the remainder of `a` divided by 7. For instance, when a is 6'd48 (-16), y = -2 and m = -2.
