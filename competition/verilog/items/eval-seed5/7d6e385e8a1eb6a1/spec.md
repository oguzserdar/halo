Write a synthesizable Verilog module named `engine_e76c4b`.

Ports:
- input  [28:0] code_in
- output [28:0] code_out

Combinational logic only, 29 bits wide (Gray code to binary). `code_in` holds a reflected binary Gray code word and `code_out` is the unsigned binary number it encodes: bit 28 of `code_out` equals bit 28 of `code_in`, and for every i from 27 down to 0, `code_out[i]` = `code_out[i+1]` XOR `code_in[i]` (so `code_out[i]` is the XOR of `code_in[28:i]`). Worked example: code_in = 29'b01100100101001111000110001000 -> code_out = 29'b01000111001110101111011110000.
