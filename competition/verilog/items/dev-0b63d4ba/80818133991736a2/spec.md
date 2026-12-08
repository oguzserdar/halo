Write a synthesizable Verilog module named `logic_5096d7`.

Ports:
- input  [27:0] a
- output [27:0] y

There is no clock; the output follows the input combinationally. `y` is the reflected binary Gray code of the unsigned binary number `a`: bit 27 of `y` equals bit 27 of `a`, and for every i from 0 to 26, `y[i]` = `a[i]` XOR `a[i+1]` (equivalently y = a ^ (a >> 1)). For instance, when a is 28'b0010000111000011111100110100, y is 28'b0011000100100010000010101110.
