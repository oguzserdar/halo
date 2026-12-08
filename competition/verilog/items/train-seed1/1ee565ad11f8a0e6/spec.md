Write a synthesizable Verilog module named `path_d0b41c`.

Ports:
- input  [6:0]  c
- input  [2:0]  d
- output [6:0]  y

A 7-bit CRC next-state function (3 data bits per step), purely combinational. LSB-first (reflected) CRC with generator polynomial x^7 + x^6 + x^3 + 1; the x^7 term is implied, and in reflected form the 7-bit constant is the bit-reverse of 7'h49, i.e. 7'h49 (7'b1001001). Start with r = `c`. The 3 data bits are folded in one at a time, `d[0]` first and `d[2]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 6; then if f is 1, XOR r with the reflected constant. `y` is the final value of r.

Worked example: c = 7'b1111001, d = 3'b101 -> y = 7'b1000110.
