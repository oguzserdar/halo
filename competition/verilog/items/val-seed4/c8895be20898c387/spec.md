Write a synthesizable Verilog module named `logic_b6f5d2`.

Ports:
- input  [13:0] din
- input  [7:0]  val
- output [13:0] dout

Behaviour (purely combinational): `dout` equals `din` except in bits 10 down to 3, which hold `val` instead (`dout[3]` is `val[0]`, `dout[10]` is `val[7]`); every other bit of `dout` is the same bit of `din`. Example: din = 14'b00100001111000, val = 8'b10100001 gives dout = 14'b00110100001000.
