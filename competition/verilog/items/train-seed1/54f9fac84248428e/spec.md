Write a synthesizable Verilog module named `path_ea9814`.

Ports:
- input  [6:0]  state
- input         din
- output [6:0]  next_state

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^7 + x^6 + x^4 + x^3 + x^2 + x + 1; the x^7 term is implied, and in reflected form the 7-bit constant is the bit-reverse of 7'h5F, i.e. 7'h7D (7'b1111101). Start with r = `state`. The single data bit `din` is folded in once. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 6; then if f is 1, XOR r with the reflected constant. `next_state` is the final value of r.

Example: state = 7'b1100011, din = 1'b0 gives next_state = 7'b1001100.
