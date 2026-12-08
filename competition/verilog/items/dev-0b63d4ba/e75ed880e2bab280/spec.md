Write a synthesizable Verilog module named `path_1c552f`.

Ports:
- input  [9:0]  a
- output [9:0]  y

Behaviour (purely combinational): `a` holds a reflected binary Gray code word and `y` is the unsigned binary number it encodes: bit 9 of `y` equals bit 9 of `a`, and for every i from 8 down to 0, `y[i]` = `y[i+1]` XOR `a[i]` (so `y[i]` is the XOR of `a[9:i]`). Example: a = 10'b0110111111 gives y = 10'b0100101010.
