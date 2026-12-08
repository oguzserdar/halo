Write a synthesizable Verilog module named `stage_5c0612`.

Ports:
- input  [7:0]  crc_in
- input  [3:0]  data
- output [7:0]  crc_out

Behaviour (purely combinational): compute one update step of a bitwise CRC register. MSB-first (non-reflected) CRC with generator polynomial x^8 + x^7 + x^4 + 1; the x^8 term is implied, so the 8-bit polynomial constant is 8'h91 (8'b10010001). Start with r = `crc_in`. The 4 data bits are folded in one at a time, `data[3]` first and `data[0]` last. For each data bit b: let f = r[7] XOR b; shift r left by one, dropping bit 7 and putting 0 in bit 0; then if f is 1, XOR r with the polynomial constant. `crc_out` is the final value of r.

Example: crc_in = 8'b10010011, data = 4'b1001 gives crc_out = 8'b00110000.
