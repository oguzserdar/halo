Write a synthesizable Verilog module named `engine_3f44b7`.

Ports:
- input  [30:0] a
- output [30:0] y

Behaviour (purely combinational): `a` holds a reflected binary Gray code word and `y` is the unsigned binary number it encodes: bit 30 of `y` equals bit 30 of `a`, and for every i from 29 down to 0, `y[i]` = `y[i+1]` XOR `a[i]` (so `y[i]` is the XOR of `a[30:i]`). Example: a = 31'b0100001000011011111000100000110 gives y = 31'b0111110000010010101111000000100.
