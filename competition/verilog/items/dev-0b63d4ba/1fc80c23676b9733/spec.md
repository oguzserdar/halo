Write a synthesizable Verilog module named `core_b6732f`.

Ports:
- input  [7:0]  din
- output [7:0]  dout

Combinational logic only, 8 bits wide (Gray code to binary). `din` holds a reflected binary Gray code word and `dout` is the unsigned binary number it encodes: bit 7 of `dout` equals bit 7 of `din`, and for every i from 6 down to 0, `dout[i]` = `dout[i+1]` XOR `din[i]` (so `dout[i]` is the XOR of `din[7:i]`). Worked example: din = 8'b01001110 -> dout = 8'b01110100.
