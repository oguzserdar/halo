Write a synthesizable Verilog module named `unit_3f7010`.

Ports:
- input  [5:0]  state
- input  [1:0]  din
- output [5:0]  next_state

Behaviour (purely combinational): compute one update step of a bitwise CRC register. MSB-first (non-reflected) CRC with generator polynomial x^6 + x^5 + 1; the x^6 term is implied, so the 6-bit polynomial constant is 6'h21 (6'b100001). Start with r = `state`. The 2 data bits are folded in one at a time, `din[1]` first and `din[0]` last. For each data bit b: let f = r[5] XOR b; shift r left by one, dropping bit 5 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `next_state` is the final value of r.

Example: state = 6'b101101, din = 2'b01 gives next_state = 6'b110110.
