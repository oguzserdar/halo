Write a synthesizable Verilog module named `unit_fe4d42`.

Ports:
- input  [29:0] x
- output [29:0] z

Behaviour (purely combinational): `x` holds a reflected binary Gray code word and `z` is the unsigned binary number it encodes: bit 29 of `z` equals bit 29 of `x`, and for every i from 28 down to 0, `z[i]` = `z[i+1]` XOR `x[i]` (so `z[i]` is the XOR of `x[29:i]`). Example: x = 30'b011110011101110110100001000001 gives z = 30'b010100010110100100111110000001.
