Write a synthesizable Verilog module named `engine_ff2b14`.

Ports:
- input  [4:0]  state
- input         din
- output [4:0]  next_state

A 5-bit CRC next-state function (1 data bit per step), purely combinational. LSB-first (reflected) CRC with generator polynomial x^5 + x^3 + x^2 + x + 1; the x^5 term is implied, and in reflected form the 5-bit constant is the bit-reverse of 5'hF, i.e. 5'h1E (5'b11110). Start with r = `state`. The single data bit `din` is folded in once. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 4; then if f is 1, XOR r with the reflected constant. `next_state` is the final value of r.

Worked example: state = 5'b11011, din = 1'b0 -> next_state = 5'b10011.
