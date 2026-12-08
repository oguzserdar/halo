Write a synthesizable Verilog module named `cell_cd1cc4`.

Ports:
- input  [4:0]  cur
- input  [3:0]  bits
- output [4:0]  nxt

Behaviour (purely combinational): compute one update step of a bitwise CRC register. MSB-first (non-reflected) CRC with generator polynomial x^5 + x^3 + 1; the x^5 term is implied, so the 5-bit polynomial constant is 5'h9 (5'b01001). Start with r = `cur`. The 4 data bits are folded in one at a time, `bits[3]` first and `bits[0]` last. For each data bit b: let f = r[4] XOR b; shift r left by one, dropping bit 4 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `nxt` is the final value of r.

Example: cur = 5'b11011, bits = 4'b1100 gives nxt = 5'b11001.
