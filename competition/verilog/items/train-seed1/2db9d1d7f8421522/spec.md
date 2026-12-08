Write a synthesizable Verilog module named `engine_434a83`.

Ports:
- input  [4:0]  c
- input  [2:0]  d
- output [4:0]  y

Combinational logic only, no clock. `y` is the CRC register value after absorbing the data on `d` into the current value `c`. MSB-first (non-reflected) CRC with generator polynomial x^5 + x^3 + x + 1; the x^5 term is implied, so the 5-bit polynomial constant is 5'hB (5'b01011). Start with r = `c`. The 3 data bits are folded in one at a time, `d[2]` first and `d[0]` last. For each data bit b: let f = r[4] XOR b; shift r left by one, dropping bit 4 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `y` is the final value of r.

For instance, when c is 5'b10111 and d is 3'b111, y is 5'b01110.
