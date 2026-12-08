Write a synthesizable Verilog module named `cell_c6eec4`.

Ports:
- input  [20:0] a
- output [20:0] y

There is no clock; the output follows the input combinationally. `a` holds a reflected binary Gray code word and `y` is the unsigned binary number it encodes: bit 20 of `y` equals bit 20 of `a`, and for every i from 19 down to 0, `y[i]` = `y[i+1]` XOR `a[i]` (so `y[i]` is the XOR of `a[20:i]`). For instance, when a is 21'b000110010000110110111, y is 21'b000100011111011011010.
