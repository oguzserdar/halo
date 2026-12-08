Write a synthesizable Verilog module named `unit_3392c2`.

Ports:
- input  [17:0] a
- output [17:0] y

Combinational logic only, 18 bits wide (Gray code to binary). `a` holds a reflected binary Gray code word and `y` is the unsigned binary number it encodes: bit 17 of `y` equals bit 17 of `a`, and for every i from 16 down to 0, `y[i]` = `y[i+1]` XOR `a[i]` (so `y[i]` is the XOR of `a[17:i]`). Worked example: a = 18'b010110010100001101 -> y = 18'b011011100111110110.
