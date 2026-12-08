Write a synthesizable Verilog module named `unit_2d5e39`.

Ports:
- input  [5:0]  a
- output [2:0]  enc
- output        v

Behaviour (purely combinational): When some bit of `a` is 1, `v` is 1 and `enc` is the bit position (0 to 5) of the lowest-numbered (least significant) 1 bit of `a`; all other 1 bits are ignored. When `a` is all zeros, `v` is 0 and `enc` is 0. Example: a = 6'b010101 gives enc = 0, v = 1.
