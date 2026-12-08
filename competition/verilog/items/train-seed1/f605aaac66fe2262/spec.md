Write a synthesizable Verilog module named `core_b72ecc`.

Ports:
- input  [3:0]  data
- output [2:0]  pos
- output        none

There is no clock; the outputs follow the input combinationally. Drive `pos`, an unsigned number, with the number of trailing zeros of `data`: how many consecutive 0 bits there are starting from the least significant bit `data[0]` and going up before the first 1. When `data` is 0 the result is 4. Also drive `none` with 1 when `data` is 0 (every bit clear), and 0 otherwise. For instance, when data is 4'b0100, pos is 2.
