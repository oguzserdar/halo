Write a synthesizable Verilog module named `block_38e128`.

Ports:
- input  [7:0]  cur
- input  [1:0]  bits
- output [7:0]  nxt

Combinational logic only, no clock. `nxt` is the CRC register value after absorbing the data on `bits` into the current value `cur`. MSB-first (non-reflected) CRC with generator polynomial x^8 + x^6 + x^4 + 1; the x^8 term is implied, so the 8-bit polynomial constant is 8'h51 (8'b01010001). Start with r = `cur`. The 2 data bits are folded in one at a time, `bits[1]` first and `bits[0]` last. For each data bit b: let f = r[7] XOR b; shift r left by one, dropping bit 7 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `nxt` is the final value of r.

For instance, when cur is 8'b10111111 and bits is 2'b01, nxt is 8'b00001111.
