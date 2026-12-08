Write a synthesizable Verilog module named `cell_a76294`.

Ports:
- input  [6:0]  din
- input  [2:0]  sh
- output [6:0]  dout

Behaviour (purely combinational): `dout` is `din` shifted right by `sh` positions (a logical shift): zeros enter at the high (bit 6) end and bits moved past the other end are lost. Amounts of 7 or more give dout = 0. `sh` is an unsigned amount from 0 to 7. Example: din = 7'b1001111, sh = 3 gives dout = 7'b0001001.
