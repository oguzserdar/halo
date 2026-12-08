Write a synthesizable Verilog module named `logic_e5e93b`.

Ports:
- input  [6:0]  cur
- input  [2:0]  bits
- output [6:0]  nxt

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^7 + x^4 + x^3 + x^2 + 1; the x^7 term is implied, and in reflected form the 7-bit constant is the bit-reverse of 7'h1D, i.e. 7'h5C (7'b1011100). Start with r = `cur`. The 3 data bits are folded in one at a time, `bits[0]` first and `bits[2]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 6; then if f is 1, XOR r with the reflected constant. `nxt` is the final value of r.

Example: cur = 7'b1011101, bits = 3'b101 gives nxt = 7'b0001011.
