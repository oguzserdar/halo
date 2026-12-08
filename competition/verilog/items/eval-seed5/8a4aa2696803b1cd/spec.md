Write a synthesizable Verilog module named `engine_fd402a`.

Ports:
- input  [13:0] din
- output [13:0] dout

Behaviour (purely combinational): `din` holds a reflected binary Gray code word and `dout` is the unsigned binary number it encodes: bit 13 of `dout` equals bit 13 of `din`, and for every i from 12 down to 0, `dout[i]` = `dout[i+1]` XOR `din[i]` (so `dout[i]` is the XOR of `din[13:i]`). Example: din = 14'b10110001100100 gives dout = 14'b11011110111000.
