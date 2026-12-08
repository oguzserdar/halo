Write a synthesizable Verilog module named `unit_f9d30a`.

Ports:
- input  [13:0] a
- output [12:0] y

There is no clock; the outputs follow the input combinationally. `a` is a two's-complement signed number (-8192 to 8191). The quotient rounds toward zero and the remainder takes the sign of `a` (or is 0), so `a` = quotient * 3 + remainder; results are driven in two's complement. Drive the outputs so that `y` is the quotient of `a` divided by 3. For instance, when a is 14'd11283 (-5101), y = -1700.
