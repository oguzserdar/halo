Write a synthesizable Verilog module named `engine_474b81`.

Ports:
- input  [12:0] din
- input  [7:0]  val
- output [12:0] dout

Combinational logic only. `dout` equals `din` except in bits 8 down to 1, which hold `val` instead (`dout[1]` is `val[0]`, `dout[8]` is `val[7]`); every other bit of `dout` is the same bit of `din`. Worked example: din = 13'b1000010011100, val = 8'b01010111 gives dout = 13'b1000010101110.
