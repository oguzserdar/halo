Write a synthesizable Verilog module named `unit_b9ccd0`.

Ports:
- input  [22:0] din
- output [22:0] dout

There is no clock; the output follows the input combinationally. `dout` is the reflected binary Gray code of the unsigned binary number `din`: bit 22 of `dout` equals bit 22 of `din`, and for every i from 0 to 21, `dout[i]` = `din[i]` XOR `din[i+1]` (equivalently dout = din ^ (din >> 1)). For instance, when din is 23'b10111110101100010110000, dout is 23'b11100001111010011101000.
