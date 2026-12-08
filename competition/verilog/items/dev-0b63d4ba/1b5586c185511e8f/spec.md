Write a synthesizable Verilog module named `engine_234fad`.

Ports:
- input  [15:0] x
- output [15:0] z

There is no clock; the output follows the input combinationally. `z` is the reflected binary Gray code of the unsigned binary number `x`: bit 15 of `z` equals bit 15 of `x`, and for every i from 0 to 14, `z[i]` = `x[i]` XOR `x[i+1]` (equivalently z = x ^ (x >> 1)). For instance, when x is 16'b0101101101011111, z is 16'b0111011011110000.
