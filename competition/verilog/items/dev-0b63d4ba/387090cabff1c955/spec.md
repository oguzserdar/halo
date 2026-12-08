Write a synthesizable Verilog module named `cell_729e9e`.

Ports:
- input  [4:0]  code_in
- output [4:0]  code_out

There is no clock; the output follows the input combinationally. `code_in` holds a reflected binary Gray code word and `code_out` is the unsigned binary number it encodes: bit 4 of `code_out` equals bit 4 of `code_in`, and for every i from 3 down to 0, `code_out[i]` = `code_out[i+1]` XOR `code_in[i]` (so `code_out[i]` is the XOR of `code_in[4:i]`). For instance, when code_in is 5'b11110, code_out is 5'b10100.
