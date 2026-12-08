Write a synthesizable Verilog module named `logic_7b001a`.

Ports:
- input  [5:0]  crc_in
- input  [3:0]  data
- output [5:0]  crc_out

A 6-bit CRC next-state function (4 data bits per step), purely combinational. MSB-first (non-reflected) CRC with generator polynomial x^6 + x^5 + x^3 + x^2 + x + 1; the x^6 term is implied, so the 6-bit polynomial constant is 6'h2F (6'b101111). Start with r = `crc_in`. The 4 data bits are folded in one at a time, `data[3]` first and `data[0]` last. For each data bit b: let f = r[5] XOR b; shift r left by one, dropping bit 5 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `crc_out` is the final value of r.

Worked example: crc_in = 6'b100111, data = 4'b1010 -> crc_out = 6'b101110.
