Write a synthesizable Verilog module named `cell_311abe`.

Ports:
- input  [7:0]  crc_in
- input  [1:0]  data
- output [7:0]  crc_out

Combinational logic only, no clock. `crc_out` is the CRC register value after absorbing the data on `data` into the current value `crc_in`. MSB-first (non-reflected) CRC with generator polynomial x^8 + x^7 + x^6 + x^5 + x^4 + x^2 + x + 1; the x^8 term is implied, so the 8-bit polynomial constant is 8'hF7 (8'b11110111). Start with r = `crc_in`. The 2 data bits are folded in one at a time, `data[1]` first and `data[0]` last. For each data bit b: let f = r[7] XOR b; shift r left by one, dropping bit 7 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `crc_out` is the final value of r.

For instance, when crc_in is 8'b10011101 and data is 2'b00, crc_out is 8'b01101101.
