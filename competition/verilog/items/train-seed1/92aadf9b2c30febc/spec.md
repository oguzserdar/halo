Write a synthesizable Verilog module named `engine_cc85c1`.

Ports:
- input  [7:0]  din
- input  [2:0]  sh
- output [7:0]  dout

Behaviour (purely combinational): `dout` is `din` rotated left by `sh` positions (bit i of `din` becomes bit (i + sh) mod 8 of `dout`); no bits are lost. `sh` is an unsigned amount from 0 to 7. Example: din = 8'b11100001, sh = 5 gives dout = 8'b00111100.
