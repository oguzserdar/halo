Write a synthesizable Verilog module named `block_60d467`.

Ports:
- input  [13:0] din
- input  [1:0]  val
- output [13:0] dout

There is no clock; the output follows the inputs combinationally. `dout` equals `din` except in bits 3 down to 2, which hold `val` instead (`dout[2]` is `val[0]`, `dout[3]` is `val[1]`); every other bit of `dout` is the same bit of `din`. For instance, din = 14'b01111010110111, val = 2'b11 gives dout = 14'b01111010111111.
