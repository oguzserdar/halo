Write a synthesizable Verilog module named `block_c019f7`.

Ports:
- input  [7:0]  crc_in
- input  [2:0]  data
- output [7:0]  crc_out

Combinational logic only, no clock. `crc_out` is the CRC register value after absorbing the data on `data` into the current value `crc_in`. LSB-first (reflected) CRC with generator polynomial x^8 + x^6 + x^4 + x + 1; the x^8 term is implied, and in reflected form the 8-bit constant is the bit-reverse of 8'h53, i.e. 8'hCA (8'b11001010). Start with r = `crc_in`. The 3 data bits are folded in one at a time, `data[0]` first and `data[2]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 7; then if f is 1, XOR r with the reflected constant. `crc_out` is the final value of r.

For instance, when crc_in is 8'b11001111 and data is 3'b011, crc_out is 8'b11010011.
