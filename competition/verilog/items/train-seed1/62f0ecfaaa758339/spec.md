Write a synthesizable Verilog module named `block_e2262c`.

Ports:
- input  [5:0]  crc_in
- input  [1:0]  data
- output [5:0]  crc_out

Combinational logic only, no clock. `crc_out` is the CRC register value after absorbing the data on `data` into the current value `crc_in`. MSB-first (non-reflected) CRC with generator polynomial x^6 + x^4 + x^3 + x^2 + x + 1; the x^6 term is implied, so the 6-bit polynomial constant is 6'h1F (6'b011111). Start with r = `crc_in`. The 2 data bits are folded in one at a time, `data[1]` first and `data[0]` last. For each data bit b: let f = r[5] XOR b; shift r left by one, dropping bit 5 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `crc_out` is the final value of r.

For instance, when crc_in is 6'b111101 and data is 2'b01, crc_out is 6'b001010.
