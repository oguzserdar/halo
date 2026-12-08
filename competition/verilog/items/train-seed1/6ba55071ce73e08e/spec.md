Write a synthesizable Verilog module named `path_9a6148`.

Ports:
- input  [5:0]  c
- input  [2:0]  d
- output [5:0]  y

Combinational logic only, no clock. `y` is the CRC register value after absorbing the data on `d` into the current value `c`. MSB-first (non-reflected) CRC with generator polynomial x^6 + x^3 + x + 1; the x^6 term is implied, so the 6-bit polynomial constant is 6'hB (6'b001011). Start with r = `c`. The 3 data bits are folded in one at a time, `d[2]` first and `d[0]` last. For each data bit b: let f = r[5] XOR b; shift r left by one, dropping bit 5 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `y` is the final value of r.

For instance, when c is 6'b100011 and d is 3'b111, y is 6'b000101.
