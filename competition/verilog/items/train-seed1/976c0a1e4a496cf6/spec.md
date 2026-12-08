Write a synthesizable Verilog module named `core_e342d7`.

Ports:
- input  [9:0]  a
- output [3:0]  q
- output        z

Combinational logic only. The 4-bit unsigned output `q` must hold the bit index (0 = least significant) of the most significant 1 bit of `a`, from 0 to 9. When `a` is 0 there is no such bit and the result is 0. Also drive `z` with 1 when `a` is 0 (every bit clear), and 0 otherwise. Worked example: a = 10'b0000001100 -> q = 3.
