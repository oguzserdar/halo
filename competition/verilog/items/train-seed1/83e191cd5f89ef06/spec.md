Write a synthesizable Verilog module named `path_7a7f78`.

Ports:
- input  [6:0]  cur
- input  [3:0]  bits
- output [6:0]  nxt

Combinational logic only, no clock. `nxt` is the CRC register value after absorbing the data on `bits` into the current value `cur`. MSB-first (non-reflected) CRC with generator polynomial x^7 + x^6 + x^5 + x^4 + 1; the x^7 term is implied, so the 7-bit polynomial constant is 7'h71 (7'b1110001). Start with r = `cur`. The 4 data bits are folded in one at a time, `bits[3]` first and `bits[0]` last. For each data bit b: let f = r[6] XOR b; shift r left by one, dropping bit 6 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `nxt` is the final value of r.

For instance, when cur is 7'b1010001 and bits is 4'b1111, nxt is 7'b1000111.
