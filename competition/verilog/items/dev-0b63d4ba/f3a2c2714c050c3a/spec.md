Write a synthesizable Verilog module named `cell_d8d570`.

Ports:
- input  [4:0]  code_in
- output [4:0]  code_out

There is no clock; the output follows the input combinationally. `code_out` is the reflected binary Gray code of the unsigned binary number `code_in`: bit 4 of `code_out` equals bit 4 of `code_in`, and for every i from 0 to 3, `code_out[i]` = `code_in[i]` XOR `code_in[i+1]` (equivalently code_out = code_in ^ (code_in >> 1)). For instance, when code_in is 5'b11101, code_out is 5'b10011.
