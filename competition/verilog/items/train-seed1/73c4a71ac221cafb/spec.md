Write a synthesizable Verilog module named `logic_daf41f`.

Ports:
- input  [5:0]  data
- output [2:0]  pos
- output        none

There is no clock; the outputs follow the input combinationally. Drive `pos`, an unsigned number, with the bit index (0 = least significant) of the most significant 1 bit of `data`, from 0 to 5. When `data` is 0 there is no such bit and the result is 0. Also drive `none` with 1 when `data` is 0 (every bit clear), and 0 otherwise. For instance, when data is 6'b010110, pos is 4.
