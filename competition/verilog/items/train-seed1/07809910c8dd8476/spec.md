Write a synthesizable Verilog module named `stage_dca71f`.

Ports:
- input  [4:0]  state
- input  [2:0]  din
- output [4:0]  next_state

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^5 + x^3 + x^2 + 1; the x^5 term is implied, and in reflected form the 5-bit constant is the bit-reverse of 5'hD, i.e. 5'h16 (5'b10110). Start with r = `state`. The 3 data bits are folded in one at a time, `din[0]` first and `din[2]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 4; then if f is 1, XOR r with the reflected constant. `next_state` is the final value of r.

Example: state = 5'b11001, din = 3'b011 gives next_state = 5'b01000.
