Write a synthesizable Verilog module named `block_0eef6c`.

Ports:
- input  [7:0]  din
- output [4:0]  div

There is no clock; the outputs follow the input combinationally. `din` is a two's-complement signed number (-128 to 127). The quotient rounds toward zero and the remainder takes the sign of `din` (or is 0), so `din` = quotient * 10 + remainder; results are driven in two's complement. Drive the outputs so that `div` is the quotient of `din` divided by 10. For instance, when din is 8'd188 (-68), div = -6.
