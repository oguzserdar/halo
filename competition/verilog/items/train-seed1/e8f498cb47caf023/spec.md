Write a synthesizable Verilog module named `block_66ab66`.

Ports:
- input  [5:0]  a
- output [2:0]  q
- output        z

There is no clock; the outputs follow the input combinationally. Drive `q`, an unsigned number, with the bit index (0 = least significant) of the least significant 1 bit of `a`, from 0 to 5. When `a` is 0 there is no such bit and the result is 0. Also drive `z` with 1 when `a` is 0 (every bit clear), and 0 otherwise. For instance, when a is 6'b001100, q is 2.
