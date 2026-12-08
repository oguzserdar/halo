Write a synthesizable Verilog module named `stage_1f6753`.

Ports:
- input  [13:0] din
- output [2:0]  mod

There is no clock; the outputs follow the input combinationally. `din` is an unsigned number (0 to 16383). Drive the outputs so that `mod` is the remainder of `din` divided by 6. For instance, when din is 14'd11123, mod = 5.
