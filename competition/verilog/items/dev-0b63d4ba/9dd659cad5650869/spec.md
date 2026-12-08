Write a synthesizable Verilog module named `cell_bf90dc`.

Ports:
- input  [18:0] x
- output [18:0] z

Behaviour (purely combinational): `x` holds a reflected binary Gray code word and `z` is the unsigned binary number it encodes: bit 18 of `z` equals bit 18 of `x`, and for every i from 17 down to 0, `z[i]` = `z[i+1]` XOR `x[i]` (so `z[i]` is the XOR of `x[18:i]`). Example: x = 19'b1011000111010110111 gives z = 19'b1101111010011011010.
