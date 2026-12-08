Write a synthesizable Verilog module named `engine_dc6841`.

Ports:
- input  [4:0]  c
- input         d
- output [4:0]  y

A 5-bit CRC next-state function (1 data bit per step), purely combinational. LSB-first (reflected) CRC with generator polynomial x^5 + x^4 + x^3 + 1; the x^5 term is implied, and in reflected form the 5-bit constant is the bit-reverse of 5'h19, i.e. 5'h13 (5'b10011). Start with r = `c`. The single data bit `d` is folded in once. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 4; then if f is 1, XOR r with the reflected constant. `y` is the final value of r.

Worked example: c = 5'b11001, d = 1'b1 -> y = 5'b01100.
