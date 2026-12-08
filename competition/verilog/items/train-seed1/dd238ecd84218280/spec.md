Write a synthesizable Verilog module named `block_a8aad3`.

Ports:
- input  [9:0]  a
- output [3:0]  enc
- output        v

Behaviour (purely combinational): When some bit of `a` is 1, `v` is 1 and `enc` is the bit position (0 to 9) of the highest-numbered (most significant) 1 bit of `a`; all other 1 bits are ignored. When `a` is all zeros, `v` is 0 and `enc` is 0. Example: a = 10'b1010110101 gives enc = 9, v = 1.
