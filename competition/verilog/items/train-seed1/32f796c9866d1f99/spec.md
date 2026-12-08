Write a synthesizable Verilog module named `block_d80ece`.

Ports:
- input  [5:0]  crc_in
- input  [1:0]  data
- output [5:0]  crc_out

Combinational logic only, no clock. `crc_out` is the CRC register value after absorbing the data on `data` into the current value `crc_in`. LSB-first (reflected) CRC with generator polynomial x^6 + x^5 + x^4 + x^2 + 1; the x^6 term is implied, and in reflected form the 6-bit constant is the bit-reverse of 6'h35, i.e. 6'h2B (6'b101011). Start with r = `crc_in`. The 2 data bits are folded in one at a time, `data[0]` first and `data[1]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 5; then if f is 1, XOR r with the reflected constant. `crc_out` is the final value of r.

For instance, when crc_in is 6'b101001 and data is 2'b00, crc_out is 6'b110100.
