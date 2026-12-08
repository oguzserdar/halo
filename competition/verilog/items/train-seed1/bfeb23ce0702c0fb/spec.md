Write a synthesizable Verilog module named `logic_af7d95`.

Ports:
- input  [6:0]  cur
- input  [2:0]  bits
- output [6:0]  nxt

A 7-bit CRC next-state function (3 data bits per step), purely combinational. MSB-first (non-reflected) CRC with generator polynomial x^7 + x^6 + x^5 + x^4 + x^2 + x + 1; the x^7 term is implied, so the 7-bit polynomial constant is 7'h77 (7'b1110111). Start with r = `cur`. The 3 data bits are folded in one at a time, `bits[2]` first and `bits[0]` last. For each data bit b: let f = r[6] XOR b; shift r left by one, dropping bit 6 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `nxt` is the final value of r.

Worked example: cur = 7'b1101101, bits = 3'b011 -> nxt = 7'b0101101.
