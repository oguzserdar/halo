Write a synthesizable Verilog module named `block_bf9019`.

Ports:
- input  [4:0]  cur
- input  [2:0]  bits
- output [4:0]  nxt

A 5-bit CRC next-state function (3 data bits per step), purely combinational. LSB-first (reflected) CRC with generator polynomial x^5 + x^4 + x^3 + x^2 + x + 1; the x^5 term is implied, and in reflected form the 5-bit constant is the bit-reverse of 5'h1F, i.e. 5'h1F (5'b11111). Start with r = `cur`. The 3 data bits are folded in one at a time, `bits[0]` first and `bits[2]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 4; then if f is 1, XOR r with the reflected constant. `nxt` is the final value of r.

Worked example: cur = 5'b11001, bits = 3'b010 -> nxt = 5'b11011.
