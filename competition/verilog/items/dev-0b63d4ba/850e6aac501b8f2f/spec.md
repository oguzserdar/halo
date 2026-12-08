Write a synthesizable Verilog module named `stage_50523c`.

Ports:
- input  [12:0] x
- output [12:0] z

There is no clock; the output follows the input combinationally. `x` holds a reflected binary Gray code word and `z` is the unsigned binary number it encodes: bit 12 of `z` equals bit 12 of `x`, and for every i from 11 down to 0, `z[i]` = `z[i+1]` XOR `x[i]` (so `z[i]` is the XOR of `x[12:i]`). For instance, when x is 13'b0111101000101, z is 13'b0101001111001.
