Write a synthesizable Verilog module named `block_bee96e`.

Ports:
- input  [3:0]  a
- output [1:0]  enc
- output        v

Behaviour (purely combinational): When some bit of `a` is 1, `v` is 1 and `enc` is the bit position (0 to 3) of the lowest-numbered (least significant) 1 bit of `a`; all other 1 bits are ignored. When `a` is all zeros, `v` is 0 and `enc` is 0. Example: a = 4'b1110 gives enc = 1, v = 1.
