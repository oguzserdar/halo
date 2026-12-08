Write a synthesizable Verilog module named `engine_ebd6a7`.

Ports:
- input  [4:0]  state
- input         din
- output [4:0]  next_state

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^5 + x^4 + x^2 + 1; the x^5 term is implied, and in reflected form the 5-bit constant is the bit-reverse of 5'h15, i.e. 5'h15 (5'b10101). Start with r = `state`. The single data bit `din` is folded in once. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 4; then if f is 1, XOR r with the reflected constant. `next_state` is the final value of r.

Example: state = 5'b11111, din = 1'b0 gives next_state = 5'b11010.
