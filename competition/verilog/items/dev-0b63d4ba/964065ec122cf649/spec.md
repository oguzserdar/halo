Write a synthesizable Verilog module named `path_995298`.

Ports:
- input  [16:0] code_in
- output [16:0] code_out

Combinational logic only, 17 bits wide (Gray code to binary). `code_in` holds a reflected binary Gray code word and `code_out` is the unsigned binary number it encodes: bit 16 of `code_out` equals bit 16 of `code_in`, and for every i from 15 down to 0, `code_out[i]` = `code_out[i+1]` XOR `code_in[i]` (so `code_out[i]` is the XOR of `code_in[16:i]`). Worked example: code_in = 17'b10001111001111001 -> code_out = 17'b11110101110101110.
