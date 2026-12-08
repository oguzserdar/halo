Write a synthesizable Verilog module named `unit_929882`.

Ports:
- input  [6:0]  state
- input  [1:0]  din
- output [6:0]  next_state

A 7-bit CRC next-state function (2 data bits per step), purely combinational. MSB-first (non-reflected) CRC with generator polynomial x^7 + x^2 + x + 1; the x^7 term is implied, so the 7-bit polynomial constant is 7'h7 (7'b0000111). Start with r = `state`. The 2 data bits are folded in one at a time, `din[1]` first and `din[0]` last. For each data bit b: let f = r[6] XOR b; shift r left by one, dropping bit 6 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `next_state` is the final value of r.

Worked example: state = 7'b1010011, din = 2'b00 -> next_state = 7'b1000010.
