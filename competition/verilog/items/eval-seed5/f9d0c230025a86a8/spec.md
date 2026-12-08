Write a synthesizable Verilog module named `stage_fb70f0`.

Ports:
- input  [14:0] x
- output [14:0] z

There is no clock; the output follows the input combinationally. `z` is the reflected binary Gray code of the unsigned binary number `x`: bit 14 of `z` equals bit 14 of `x`, and for every i from 0 to 13, `z[i]` = `x[i]` XOR `x[i+1]` (equivalently z = x ^ (x >> 1)). For instance, when x is 15'b011100110110010, z is 15'b010010101101011.
