Write a synthesizable Verilog module named `cell_e6ed94`.

Ports:
- input  [25:0] code_in
- output [25:0] code_out

Combinational logic only, 26 bits wide (Gray code to binary). `code_in` holds a reflected binary Gray code word and `code_out` is the unsigned binary number it encodes: bit 25 of `code_out` equals bit 25 of `code_in`, and for every i from 24 down to 0, `code_out[i]` = `code_out[i+1]` XOR `code_in[i]` (so `code_out[i]` is the XOR of `code_in[25:i]`). Worked example: code_in = 26'b00100111000100000010100010 -> code_out = 26'b00111010000111111100111100.
