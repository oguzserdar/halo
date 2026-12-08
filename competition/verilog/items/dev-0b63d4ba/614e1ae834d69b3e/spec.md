Write a synthesizable Verilog module named `block_ca5847`.

Ports:
- input  [23:0] a
- output [23:0] y

Combinational logic only, 24 bits wide (binary to Gray code). `y` is the reflected binary Gray code of the unsigned binary number `a`: bit 23 of `y` equals bit 23 of `a`, and for every i from 0 to 22, `y[i]` = `a[i]` XOR `a[i+1]` (equivalently y = a ^ (a >> 1)). Worked example: a = 24'b101100110001111101101000 -> y = 24'b111010101001000011011100.
