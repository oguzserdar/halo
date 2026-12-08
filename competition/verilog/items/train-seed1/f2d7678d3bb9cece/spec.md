Write a synthesizable Verilog module named `core_13d819`.

Ports:
- input  [5:0]  crc_in
- input         data
- output [5:0]  crc_out

Combinational logic only, no clock. `crc_out` is the CRC register value after absorbing the data on `data` into the current value `crc_in`. LSB-first (reflected) CRC with generator polynomial x^6 + x^5 + x^4 + x^3 + 1; the x^6 term is implied, and in reflected form the 6-bit constant is the bit-reverse of 6'h39, i.e. 6'h27 (6'b100111). Start with r = `crc_in`. The single data bit `data` is folded in once. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 5; then if f is 1, XOR r with the reflected constant. `crc_out` is the final value of r.

For instance, when crc_in is 6'b100111 and data is 1'b0, crc_out is 6'b110100.
