Write a synthesizable Verilog module named `stage_30169e`.

Ports:
- input  [7:0]  cur
- input  [3:0]  bits
- output [7:0]  nxt

Behaviour (purely combinational): compute one update step of a bitwise CRC register. MSB-first (non-reflected) CRC with generator polynomial x^8 + x^7 + x^6 + x^5 + x^2 + x + 1; the x^8 term is implied, so the 8-bit polynomial constant is 8'hE7 (8'b11100111). Start with r = `cur`. The 4 data bits are folded in one at a time, `bits[3]` first and `bits[0]` last. For each data bit b: let f = r[7] XOR b; shift r left by one, dropping bit 7 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `nxt` is the final value of r.

Example: cur = 8'b10100001, bits = 4'b0010 gives nxt = 8'b10110100.
