Write a synthesizable Verilog module named `engine_e192c5`.

Ports:
- input  [13:0] a
- output [13:0] y

There is no clock; the output follows the input combinationally. `y` is the reflected binary Gray code of the unsigned binary number `a`: bit 13 of `y` equals bit 13 of `a`, and for every i from 0 to 12, `y[i]` = `a[i]` XOR `a[i+1]` (equivalently y = a ^ (a >> 1)). For instance, when a is 14'b10001000100000, y is 14'b11001100110000.
