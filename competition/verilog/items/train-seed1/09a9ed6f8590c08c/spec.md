Write a synthesizable Verilog module named `logic_b11fc4`.

Ports:
- input  [4:0]  crc_in
- input  [3:0]  data
- output [4:0]  crc_out

Combinational logic only, no clock. `crc_out` is the CRC register value after absorbing the data on `data` into the current value `crc_in`. MSB-first (non-reflected) CRC with generator polynomial x^5 + x^4 + x^3 + x^2 + 1; the x^5 term is implied, so the 5-bit polynomial constant is 5'h1D (5'b11101). Start with r = `crc_in`. The 4 data bits are folded in one at a time, `data[3]` first and `data[0]` last. For each data bit b: let f = r[4] XOR b; shift r left by one, dropping bit 4 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `crc_out` is the final value of r.

For instance, when crc_in is 5'b10001 and data is 4'b0111, crc_out is 5'b11000.
