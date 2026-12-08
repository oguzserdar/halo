Write a synthesizable Verilog module named `path_4fe4a3`.

Ports:
- input  [5:0]  crc_in
- input  [2:0]  data
- output [5:0]  crc_out

Behaviour (purely combinational): compute one update step of a bitwise CRC register. MSB-first (non-reflected) CRC with generator polynomial x^6 + x^5 + x^4 + x + 1; the x^6 term is implied, so the 6-bit polynomial constant is 6'h33 (6'b110011). Start with r = `crc_in`. The 3 data bits are folded in one at a time, `data[2]` first and `data[0]` last. For each data bit b: let f = r[5] XOR b; shift r left by one, dropping bit 5 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `crc_out` is the final value of r.

Example: crc_in = 6'b110011, data = 3'b110 gives crc_out = 6'b011000.
