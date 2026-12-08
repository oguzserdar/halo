Write a synthesizable Verilog module named `engine_977e55`.

Ports:
- input  [5:0]  cur
- input  [3:0]  bits
- output [5:0]  nxt

Behaviour (purely combinational): compute one update step of a bitwise CRC register. MSB-first (non-reflected) CRC with generator polynomial x^6 + x^3 + 1; the x^6 term is implied, so the 6-bit polynomial constant is 6'h9 (6'b001001). Start with r = `cur`. The 4 data bits are folded in one at a time, `bits[3]` first and `bits[0]` last. For each data bit b: let f = r[5] XOR b; shift r left by one, dropping bit 5 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `nxt` is the final value of r.

Example: cur = 6'b100111, bits = 4'b1101 gives nxt = 6'b010100.
