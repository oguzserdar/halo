Write a synthesizable Verilog module named `block_186f94`.

Ports:
- input  [7:0]  state
- input  [1:0]  din
- output [7:0]  next_state

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^8 + x^7 + x^5 + x^3 + x + 1; the x^8 term is implied, and in reflected form the 8-bit constant is the bit-reverse of 8'hAB, i.e. 8'hD5 (8'b11010101). Start with r = `state`. The 2 data bits are folded in one at a time, `din[0]` first and `din[1]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 7; then if f is 1, XOR r with the reflected constant. `next_state` is the final value of r.

Example: state = 8'b11111001, din = 2'b11 gives next_state = 8'b11101011.
