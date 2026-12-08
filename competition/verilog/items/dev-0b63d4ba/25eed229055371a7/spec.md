Write a synthesizable Verilog module named `core_e2c051`.

Ports:
- input  [2:0]  x
- output [2:0]  z

Combinational logic only, 3 bits wide (binary to Gray code). `z` is the reflected binary Gray code of the unsigned binary number `x`: bit 2 of `z` equals bit 2 of `x`, and for every i from 0 to 1, `z[i]` = `x[i]` XOR `x[i+1]` (equivalently z = x ^ (x >> 1)). Worked example: x = 3'b100 -> z = 3'b110.
