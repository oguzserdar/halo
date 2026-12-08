Write a synthesizable Verilog module named `cell_e51f97`.

Ports:
- input  [9:0]  a
- output [9:0]  y

Combinational logic only, 10 bits wide (binary to Gray code). `y` is the reflected binary Gray code of the unsigned binary number `a`: bit 9 of `y` equals bit 9 of `a`, and for every i from 0 to 8, `y[i]` = `a[i]` XOR `a[i+1]` (equivalently y = a ^ (a >> 1)). Worked example: a = 10'b1011000010 -> y = 10'b1110100011.
