Write a synthesizable Verilog module named `logic_9d3409`.

Ports:
- input  [4:0]  crc_in
- input  [3:0]  data
- output [4:0]  crc_out

A 5-bit CRC next-state function (4 data bits per step), purely combinational. MSB-first (non-reflected) CRC with generator polynomial x^5 + x^2 + x + 1; the x^5 term is implied, so the 5-bit polynomial constant is 5'h7 (5'b00111). Start with r = `crc_in`. The 4 data bits are folded in one at a time, `data[3]` first and `data[0]` last. For each data bit b: let f = r[4] XOR b; shift r left by one, dropping bit 4 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `crc_out` is the final value of r.

Worked example: crc_in = 5'b11101, data = 4'b0010 -> crc_out = 5'b10011.
