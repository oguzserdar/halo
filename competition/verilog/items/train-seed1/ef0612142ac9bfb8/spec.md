Write a synthesizable Verilog module named `block_6bf61e`.

Ports:
- input  [7:0]  state
- input         din
- output [7:0]  next_state

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^8 + 1; the x^8 term is implied, and in reflected form the 8-bit constant is the bit-reverse of 8'h1, i.e. 8'h80 (8'b10000000). Start with r = `state`. The single data bit `din` is folded in once. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 7; then if f is 1, XOR r with the reflected constant. `next_state` is the final value of r.

Example: state = 8'b11111111, din = 1'b0 gives next_state = 8'b11111111.
