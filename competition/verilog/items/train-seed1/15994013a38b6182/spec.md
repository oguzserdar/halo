Write a synthesizable Verilog module named `block_e5756c`.

Ports:
- input  [9:0]  req
- output [9:0]  grant
- output        valid

Behaviour (purely combinational): When some bit of `req` is 1, `valid` is 1 and `grant` has exactly one bit set: the bit at the same position as the lowest-numbered (least significant) 1 bit of `req`; all other 1 bits of `req` are ignored. When `req` is all zeros, `valid` is 0 and `grant` is all zeros. Example: req = 10'b1000111101 gives grant = 10'b0000000001, valid = 1.
