Write a synthesizable Verilog module named `unit_8cc205`.

Ports:
- input  [17:0] x
- output [17:0] z

There is no clock; the output follows the input combinationally. `z` is the reflected binary Gray code of the unsigned binary number `x`: bit 17 of `z` equals bit 17 of `x`, and for every i from 0 to 16, `z[i]` = `x[i]` XOR `x[i+1]` (equivalently z = x ^ (x >> 1)). For instance, when x is 18'b011111100111001100, z is 18'b010000010100101010.
