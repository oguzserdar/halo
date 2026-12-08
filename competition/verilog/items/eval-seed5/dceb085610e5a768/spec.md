Write a synthesizable Verilog module named `unit_027ecb`.

Ports:
- input  [19:0] a
- output [19:0] y

There is no clock; the output follows the input combinationally. `a` holds a reflected binary Gray code word and `y` is the unsigned binary number it encodes: bit 19 of `y` equals bit 19 of `a`, and for every i from 18 down to 0, `y[i]` = `y[i+1]` XOR `a[i]` (so `y[i]` is the XOR of `a[19:i]`). For instance, when a is 20'b01001110001100110011, y is 20'b01110100001000100010.
