Write a synthesizable Verilog module named `stage_f45d6f`.

Ports:
- input  [14:0] x
- output [14:0] z

Combinational logic only, 15 bits wide (Gray code to binary). `x` holds a reflected binary Gray code word and `z` is the unsigned binary number it encodes: bit 14 of `z` equals bit 14 of `x`, and for every i from 13 down to 0, `z[i]` = `z[i+1]` XOR `x[i]` (so `z[i]` is the XOR of `x[14:i]`). Worked example: x = 15'b011111011101010 -> z = 15'b010101101001100.
