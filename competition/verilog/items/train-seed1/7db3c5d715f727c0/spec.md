Write a synthesizable Verilog module named `core_179e9f`.

Ports:
- input  [7:0]  cur
- input  [1:0]  bits
- output [7:0]  nxt

A 8-bit CRC next-state function (2 data bits per step), purely combinational. LSB-first (reflected) CRC with generator polynomial x^8 + x^7 + x^4 + x^2 + 1; the x^8 term is implied, and in reflected form the 8-bit constant is the bit-reverse of 8'h95, i.e. 8'hA9 (8'b10101001). Start with r = `cur`. The 2 data bits are folded in one at a time, `bits[0]` first and `bits[1]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 7; then if f is 1, XOR r with the reflected constant. `nxt` is the final value of r.

Worked example: cur = 8'b11111111, bits = 2'b01 -> nxt = 8'b10010110.
