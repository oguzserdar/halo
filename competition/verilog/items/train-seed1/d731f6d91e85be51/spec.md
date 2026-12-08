Write a synthesizable Verilog module named `core_defae4`.

Ports:
- input  [6:0]  cur
- input  [2:0]  bits
- output [6:0]  nxt

Combinational logic only, no clock. `nxt` is the CRC register value after absorbing the data on `bits` into the current value `cur`. MSB-first (non-reflected) CRC with generator polynomial x^7 + x^4 + x + 1; the x^7 term is implied, so the 7-bit polynomial constant is 7'h13 (7'b0010011). Start with r = `cur`. The 3 data bits are folded in one at a time, `bits[2]` first and `bits[0]` last. For each data bit b: let f = r[6] XOR b; shift r left by one, dropping bit 6 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `nxt` is the final value of r.

For instance, when cur is 7'b1101101 and bits is 3'b010, nxt is 7'b0100100.
