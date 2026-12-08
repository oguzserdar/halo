Write a synthesizable Verilog module named `unit_a3d1fa`.

Ports:
- input  [14:0] din
- output [14:0] dout

Behaviour (purely combinational): `dout` is the 6-bit field `din[12:7]` sign-extended to 15 bits: the low 6 bits of `dout` are `din[12:7]` (`dout[0]` is `din[7]`) and every higher bit of `dout` copies `din[12]`. Example: din = 15'b111100101000010 gives dout = 15'b111111111110010.
