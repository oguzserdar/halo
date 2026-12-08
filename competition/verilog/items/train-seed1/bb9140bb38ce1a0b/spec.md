Write a synthesizable Verilog module named `unit_df32b0`.

Ports:
- input  [5:0]  state
- input         din
- output [5:0]  next_state

A 6-bit CRC next-state function (1 data bit per step), purely combinational. LSB-first (reflected) CRC with generator polynomial x^6 + x^4 + x^3 + x^2 + 1; the x^6 term is implied, and in reflected form the 6-bit constant is the bit-reverse of 6'h1D, i.e. 6'h2E (6'b101110). Start with r = `state`. The single data bit `din` is folded in once. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 5; then if f is 1, XOR r with the reflected constant. `next_state` is the final value of r.

Worked example: state = 6'b100111, din = 1'b0 -> next_state = 6'b111101.
