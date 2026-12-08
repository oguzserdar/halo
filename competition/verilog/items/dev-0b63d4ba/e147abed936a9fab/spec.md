Write a synthesizable Verilog module named `stage_ce25a8`.

Ports:
- input  [3:0]  x
- output [3:0]  z

There is no clock; the output follows the input combinationally. `z` is the reflected binary Gray code of the unsigned binary number `x`: bit 3 of `z` equals bit 3 of `x`, and for every i from 0 to 2, `z[i]` = `x[i]` XOR `x[i+1]` (equivalently z = x ^ (x >> 1)). For instance, when x is 4'b1101, z is 4'b1011.
