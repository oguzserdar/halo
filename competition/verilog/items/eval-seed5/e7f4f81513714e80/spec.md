Write a synthesizable Verilog module named `unit_52dda6`.

Ports:
- input  [23:0] code_in
- output [23:0] code_out

Behaviour (purely combinational): `code_in` holds a reflected binary Gray code word and `code_out` is the unsigned binary number it encodes: bit 23 of `code_out` equals bit 23 of `code_in`, and for every i from 22 down to 0, `code_out[i]` = `code_out[i+1]` XOR `code_in[i]` (so `code_out[i]` is the XOR of `code_in[23:i]`). Example: code_in = 24'b001001001111010101110000 gives code_out = 24'b001110001010011001011111.
