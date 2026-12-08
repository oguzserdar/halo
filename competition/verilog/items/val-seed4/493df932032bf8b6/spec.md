Write a synthesizable Verilog module named `cell_d90d61`.

Ports:
- input  [14:0] din
- output [4:0]  dout

Behaviour (purely combinational): `dout` is the 5-bit field `din[13:9]`: `dout[0]` is `din[9]` and `dout[4]` is `din[13]`. Example: din = 15'b111000010111000 gives dout = 5'b11000.
