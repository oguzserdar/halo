Write a synthesizable Verilog module named `unit_d0317e`.

Ports:
- input  [10:0] a
- output [10:0] y

Combinational logic only, 11 bits wide (Gray code to binary). `a` holds a reflected binary Gray code word and `y` is the unsigned binary number it encodes: bit 10 of `y` equals bit 10 of `a`, and for every i from 9 down to 0, `y[i]` = `y[i+1]` XOR `a[i]` (so `y[i]` is the XOR of `a[10:i]`). Worked example: a = 11'b01100100000 -> y = 11'b01000111111.
