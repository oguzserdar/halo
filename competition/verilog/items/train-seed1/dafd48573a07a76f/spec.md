Write a synthesizable Verilog module named `cell_56f2f6`.

Ports:
- input  [4:0]  crc_in
- input  [2:0]  data
- output [4:0]  crc_out

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^5 + x^3 + x^2 + x + 1; the x^5 term is implied, and in reflected form the 5-bit constant is the bit-reverse of 5'hF, i.e. 5'h1E (5'b11110). Start with r = `crc_in`. The 3 data bits are folded in one at a time, `data[0]` first and `data[2]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 4; then if f is 1, XOR r with the reflected constant. `crc_out` is the final value of r.

Example: crc_in = 5'b10001, data = 3'b011 gives crc_out = 5'b01101.
