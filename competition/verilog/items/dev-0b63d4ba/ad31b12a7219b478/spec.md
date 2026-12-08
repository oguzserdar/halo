Write a synthesizable Verilog module named `path_17e6a5`.

Ports:
- input  [27:0] a
- output [27:0] y

Behaviour (purely combinational): `a` holds a reflected binary Gray code word and `y` is the unsigned binary number it encodes: bit 27 of `y` equals bit 27 of `a`, and for every i from 26 down to 0, `y[i]` = `y[i+1]` XOR `a[i]` (so `y[i]` is the XOR of `a[27:i]`). Example: a = 28'b1010111000101110100001101011 gives y = 28'b1100101111001011000001001101.
