Write a synthesizable Verilog module named `core_21dc6f`.

Ports:
- input  [29:0] code_in
- output [29:0] code_out

Behaviour (purely combinational): `code_out` is the reflected binary Gray code of the unsigned binary number `code_in`: bit 29 of `code_out` equals bit 29 of `code_in`, and for every i from 0 to 28, `code_out[i]` = `code_in[i]` XOR `code_in[i+1]` (equivalently code_out = code_in ^ (code_in >> 1)). Example: code_in = 30'b011001101111011000010010100001 gives code_out = 30'b010101011000110100011011110001.
