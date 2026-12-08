Write a synthesizable Verilog module named `cell_e87356`.

Ports:
- input  [16:0] a
- output [16:0] y

Combinational logic only, 17 bits wide (binary to Gray code). `y` is the reflected binary Gray code of the unsigned binary number `a`: bit 16 of `y` equals bit 16 of `a`, and for every i from 0 to 15, `y[i]` = `a[i]` XOR `a[i+1]` (equivalently y = a ^ (a >> 1)). Worked example: a = 17'b01010011010010001 -> y = 17'b01111010111011001.
