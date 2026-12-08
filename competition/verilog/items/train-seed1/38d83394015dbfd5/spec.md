Write a synthesizable Verilog module named `unit_0aaed0`.

Ports:
- input  [5:0]  c
- input  [3:0]  d
- output [5:0]  y

Combinational logic only, no clock. `y` is the CRC register value after absorbing the data on `d` into the current value `c`. LSB-first (reflected) CRC with generator polynomial x^6 + x^5 + x^2 + 1; the x^6 term is implied, and in reflected form the 6-bit constant is the bit-reverse of 6'h25, i.e. 6'h29 (6'b101001). Start with r = `c`. The 4 data bits are folded in one at a time, `d[0]` first and `d[3]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 5; then if f is 1, XOR r with the reflected constant. `y` is the final value of r.

For instance, when c is 6'b101101 and d is 4'b0100, y is 6'b011001.
