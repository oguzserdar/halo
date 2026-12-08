Write a synthesizable Verilog module named `engine_eb8e6a`.

Ports:
- input  [7:0]  din
- input  [2:0]  sh
- output [7:0]  dout

A combinational shift unit with no clock. `dout` is `din`, read as a two's-complement number, shifted right by `sh` positions (an arithmetic shift): every vacated high bit receives a copy of the sign bit `din[7]`, and bits shifted out of bit 0 are lost. Treat `sh` as unsigned (0 to 7). For instance, din = 8'b10000101 and sh = 5 produce dout = 8'b11111100.
