Write a synthesizable Verilog module named `block_392081`.

Ports:
- input  [4:0]  cur
- input         bits
- output [4:0]  nxt

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^5 + x^3 + x + 1; the x^5 term is implied, and in reflected form the 5-bit constant is the bit-reverse of 5'hB, i.e. 5'h1A (5'b11010). Start with r = `cur`. The single data bit `bits` is folded in once. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 4; then if f is 1, XOR r with the reflected constant. `nxt` is the final value of r.

Example: cur = 5'b10101, bits = 1'b1 gives nxt = 5'b01010.
