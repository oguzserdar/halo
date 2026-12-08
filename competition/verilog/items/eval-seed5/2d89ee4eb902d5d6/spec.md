Write a synthesizable Verilog module named `engine_be67b8`.

Ports:
- input  [31:0] a
- output [31:0] y

Combinational logic only, 32 bits wide (binary to Gray code). `y` is the reflected binary Gray code of the unsigned binary number `a`: bit 31 of `y` equals bit 31 of `a`, and for every i from 0 to 30, `y[i]` = `a[i]` XOR `a[i+1]` (equivalently y = a ^ (a >> 1)). Worked example: a = 32'b00000011011101001011011010101011 -> y = 32'b00000010110011101110110111111110.
