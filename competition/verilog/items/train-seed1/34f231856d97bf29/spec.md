Write a synthesizable Verilog module named `path_c47772`.

Ports:
- input  [6:0]  crc_in
- input  [3:0]  data
- output [6:0]  crc_out

Combinational logic only, no clock. `crc_out` is the CRC register value after absorbing the data on `data` into the current value `crc_in`. LSB-first (reflected) CRC with generator polynomial x^7 + x^5 + x^3 + 1; the x^7 term is implied, and in reflected form the 7-bit constant is the bit-reverse of 7'h29, i.e. 7'h4A (7'b1001010). Start with r = `crc_in`. The 4 data bits are folded in one at a time, `data[0]` first and `data[3]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 6; then if f is 1, XOR r with the reflected constant. `crc_out` is the final value of r.

For instance, when crc_in is 7'b1001101 and data is 4'b1000, crc_out is 7'b0001101.
