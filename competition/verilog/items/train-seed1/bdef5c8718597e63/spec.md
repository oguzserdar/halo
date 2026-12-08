Write a synthesizable Verilog module named `block_b36fd1`.

Ports:
- input  [6:0]  c
- input  [1:0]  d
- output [6:0]  y

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^7 + x^6 + x^4 + x^3 + x^2 + x + 1; the x^7 term is implied, and in reflected form the 7-bit constant is the bit-reverse of 7'h5F, i.e. 7'h7D (7'b1111101). Start with r = `c`. The 2 data bits are folded in one at a time, `d[0]` first and `d[1]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 6; then if f is 1, XOR r with the reflected constant. `y` is the final value of r.

Example: c = 7'b1100001, d = 2'b11 gives y = 7'b1100101.
