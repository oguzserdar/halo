Write a synthesizable Verilog module named `cell_eb1c3b`.

Ports:
- input  [9:0]  din
- input  [4:0]  val
- output [9:0]  dout

Combinational logic only. `dout` equals `din` except in bits 8 down to 4, which hold `val` instead (`dout[4]` is `val[0]`, `dout[8]` is `val[4]`); every other bit of `dout` is the same bit of `din`. Worked example: din = 10'b0001111111, val = 5'b01011 gives dout = 10'b0010111111.
