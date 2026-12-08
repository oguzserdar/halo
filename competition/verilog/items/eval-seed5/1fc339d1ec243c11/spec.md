Write a synthesizable Verilog module named `stage_501843`.

Ports:
- input  [6:0]  code_in
- output [6:0]  code_out

Combinational logic only, 7 bits wide (binary to Gray code). `code_out` is the reflected binary Gray code of the unsigned binary number `code_in`: bit 6 of `code_out` equals bit 6 of `code_in`, and for every i from 0 to 5, `code_out[i]` = `code_in[i]` XOR `code_in[i+1]` (equivalently code_out = code_in ^ (code_in >> 1)). Worked example: code_in = 7'b1011111 -> code_out = 7'b1110000.
