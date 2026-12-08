Write a synthesizable Verilog module named `block_6feed5`.

Ports:
- input  [25:0] code_in
- output [25:0] code_out

Behaviour (purely combinational): `code_out` is the reflected binary Gray code of the unsigned binary number `code_in`: bit 25 of `code_out` equals bit 25 of `code_in`, and for every i from 0 to 24, `code_out[i]` = `code_in[i]` XOR `code_in[i+1]` (equivalently code_out = code_in ^ (code_in >> 1)). Example: code_in = 26'b00000111010111001010101010 gives code_out = 26'b00000100111100101111111111.
