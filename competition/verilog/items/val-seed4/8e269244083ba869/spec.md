Write a synthesizable Verilog module named `unit_c0e4e6`.

Ports:
- input  [11:0] dividend
- output [2:0]  rem

There is no clock; the outputs follow the input combinationally. `dividend` is an unsigned number (0 to 4095). Drive the outputs so that `rem` is the remainder of `dividend` divided by 7. For instance, when dividend is 12'd360, rem = 3.
