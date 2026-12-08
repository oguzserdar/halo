Write a synthesizable Verilog module named `core_9927f0`.

Ports:
- input  [7:0]  din
- input  [1:0]  val
- output [7:0]  dout

Behaviour (purely combinational): `dout` equals `din` except in bits 6 down to 5, which hold `val` instead (`dout[5]` is `val[0]`, `dout[6]` is `val[1]`); every other bit of `dout` is the same bit of `din`. Example: din = 8'b11001111, val = 2'b11 gives dout = 8'b11101111.
