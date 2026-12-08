Write a synthesizable Verilog module named `stage_2317fb`.

Ports:
- input  [30:0] x
- output [30:0] z

There is no clock; the output follows the input combinationally. `z` is the reflected binary Gray code of the unsigned binary number `x`: bit 30 of `z` equals bit 30 of `x`, and for every i from 0 to 29, `z[i]` = `x[i]` XOR `x[i+1]` (equivalently z = x ^ (x >> 1)). For instance, when x is 31'b0110010110111011110110111101011, z is 31'b0101011101100110001101100011110.
