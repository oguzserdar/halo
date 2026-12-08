Write a synthesizable Verilog module named `path_b2964f`.

Ports:
- input  [28:0] x
- output [28:0] z

Combinational logic only, 29 bits wide (binary to Gray code). `z` is the reflected binary Gray code of the unsigned binary number `x`: bit 28 of `z` equals bit 28 of `x`, and for every i from 0 to 27, `z[i]` = `x[i]` XOR `x[i+1]` (equivalently z = x ^ (x >> 1)). Worked example: x = 29'b00110100100010001011000101010 -> z = 29'b00101110110011001110100111111.
