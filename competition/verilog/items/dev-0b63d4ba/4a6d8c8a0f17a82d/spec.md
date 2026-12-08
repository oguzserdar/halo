Write a synthesizable Verilog module named `block_cab586`.

Ports:
- input  [26:0] x
- output [26:0] z

Behaviour (purely combinational): `x` holds a reflected binary Gray code word and `z` is the unsigned binary number it encodes: bit 26 of `z` equals bit 26 of `x`, and for every i from 25 down to 0, `z[i]` = `z[i+1]` XOR `x[i]` (so `z[i]` is the XOR of `x[26:i]`). Example: x = 27'b011001000100001011001100101 gives z = 27'b010001111000001101110111001.
