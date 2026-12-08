Write a synthesizable Verilog module named `block_117b1e`.

Ports:
- input  [6:0]  state
- input  [3:0]  din
- output [6:0]  next_state

Behaviour (purely combinational): compute one update step of a bitwise CRC register. MSB-first (non-reflected) CRC with generator polynomial x^7 + x^6 + x^3 + x^2 + x + 1; the x^7 term is implied, so the 7-bit polynomial constant is 7'h4F (7'b1001111). Start with r = `state`. The 4 data bits are folded in one at a time, `din[3]` first and `din[0]` last. For each data bit b: let f = r[6] XOR b; shift r left by one, dropping bit 6 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `next_state` is the final value of r.

Example: state = 7'b1011111, din = 4'b1011 gives next_state = 7'b1110000.
