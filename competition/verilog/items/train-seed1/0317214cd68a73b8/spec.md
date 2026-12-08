Write a synthesizable Verilog module named `cell_eb4280`.

Ports:
- input  [6:0]  c
- input         d
- output [6:0]  y

Combinational logic only, no clock. `y` is the CRC register value after absorbing the data on `d` into the current value `c`. MSB-first (non-reflected) CRC with generator polynomial x^7 + x^6 + x^5 + x^4 + x^3 + x^2 + 1; the x^7 term is implied, so the 7-bit polynomial constant is 7'h7D (7'b1111101). Start with r = `c`. The single data bit `d` is folded in once. For each data bit b: let f = r[6] XOR b; shift r left by one, dropping bit 6 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `y` is the final value of r.

For instance, when c is 7'b1111111 and d is 1'b1, y is 7'b1111110.
