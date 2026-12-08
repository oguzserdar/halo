Write a synthesizable Verilog module named `logic_613b4a`.

Ports:
- input  [24:0] din
- output [24:0] dout

Behaviour (purely combinational): `din` holds a reflected binary Gray code word and `dout` is the unsigned binary number it encodes: bit 24 of `dout` equals bit 24 of `din`, and for every i from 23 down to 0, `dout[i]` = `dout[i+1]` XOR `din[i]` (so `dout[i]` is the XOR of `din[24:i]`). Example: din = 25'b0010001101101000110100101 gives dout = 25'b0011110110110000100111001.
