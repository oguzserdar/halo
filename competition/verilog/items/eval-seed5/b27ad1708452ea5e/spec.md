Write a synthesizable Verilog module named `path_c0d6bb`.

Ports:
- input  [31:0] din
- output [31:0] dout

Behaviour (purely combinational): `din` holds a reflected binary Gray code word and `dout` is the unsigned binary number it encodes: bit 31 of `dout` equals bit 31 of `din`, and for every i from 30 down to 0, `dout[i]` = `dout[i+1]` XOR `din[i]` (so `dout[i]` is the XOR of `din[31:i]`). Example: din = 32'b10011111000101000001001111000010 gives dout = 32'b11101010000110000001110101111100.
