Write a synthesizable Verilog module named `cell_e285ee`.

Ports:
- input  [5:0]  cur
- input         bits
- output [5:0]  nxt

Combinational logic only, no clock. `nxt` is the CRC register value after absorbing the data on `bits` into the current value `cur`. MSB-first (non-reflected) CRC with generator polynomial x^6 + x + 1; the x^6 term is implied, so the 6-bit polynomial constant is 6'h3 (6'b000011). Start with r = `cur`. The single data bit `bits` is folded in once. For each data bit b: let f = r[5] XOR b; shift r left by one, dropping bit 5 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `nxt` is the final value of r.

For instance, when cur is 6'b100111 and bits is 1'b0, nxt is 6'b001101.
