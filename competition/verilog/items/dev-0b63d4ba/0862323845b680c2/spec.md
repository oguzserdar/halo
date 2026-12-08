Write a synthesizable Verilog module named `path_71a35d`.

Ports:
- input  [15:0] din
- output [15:0] dout

Combinational logic only, 16 bits wide (Gray code to binary). `din` holds a reflected binary Gray code word and `dout` is the unsigned binary number it encodes: bit 15 of `dout` equals bit 15 of `din`, and for every i from 14 down to 0, `dout[i]` = `dout[i+1]` XOR `din[i]` (so `dout[i]` is the XOR of `din[15:i]`). Worked example: din = 16'b1000101011000111 -> dout = 16'b1111001101111010.
