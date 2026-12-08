Write a synthesizable Verilog module named `logic_5ed58e`.

Ports:
- input  [7:0]  state
- input  [3:0]  din
- output [7:0]  next_state

Behaviour (purely combinational): compute one update step of a bitwise CRC register. MSB-first (non-reflected) CRC with generator polynomial x^8 + x^6 + x^5 + x^4 + x^3 + x^2 + 1; the x^8 term is implied, so the 8-bit polynomial constant is 8'h7D (8'b01111101). Start with r = `state`. The 4 data bits are folded in one at a time, `din[3]` first and `din[0]` last. For each data bit b: let f = r[7] XOR b; shift r left by one, dropping bit 7 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `next_state` is the final value of r.

Example: state = 8'b11010001, din = 4'b0010 gives next_state = 8'b01110001.
