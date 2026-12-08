Write a synthesizable Verilog module named `engine_0bf49e`.

Ports:
- input  [7:0]  c
- input         d
- output [7:0]  y

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^8 + x^7 + x^6 + x^4 + x^3 + 1; the x^8 term is implied, and in reflected form the 8-bit constant is the bit-reverse of 8'hD9, i.e. 8'h9B (8'b10011011). Start with r = `c`. The single data bit `d` is folded in once. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 7; then if f is 1, XOR r with the reflected constant. `y` is the final value of r.

Example: c = 8'b11001011, d = 1'b0 gives y = 8'b11111110.
