Write a synthesizable Verilog module named `core_c9e2c4`.

Ports:
- input  [21:0] a
- output [21:0] y

Combinational logic only, 22 bits wide (Gray code to binary). `a` holds a reflected binary Gray code word and `y` is the unsigned binary number it encodes: bit 21 of `y` equals bit 21 of `a`, and for every i from 20 down to 0, `y[i]` = `y[i+1]` XOR `a[i]` (so `y[i]` is the XOR of `a[21:i]`). Worked example: a = 22'b1101101001010101111111 -> y = 22'b1001001110011001010101.
