Write a synthesizable Verilog module named `logic_f709e7`.

Ports:
- input  [24:0] a
- output [24:0] y

Combinational logic only, 25 bits wide (binary to Gray code). `y` is the reflected binary Gray code of the unsigned binary number `a`: bit 24 of `y` equals bit 24 of `a`, and for every i from 0 to 23, `y[i]` = `a[i]` XOR `a[i+1]` (equivalently y = a ^ (a >> 1)). Worked example: a = 25'b1110011101100101101100100 -> y = 25'b1001010011010111011010110.
