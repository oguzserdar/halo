Write a synthesizable Verilog module named `logic_b36337`.

Ports:
- input  [5:0]  crc_in
- input  [3:0]  data
- output [5:0]  crc_out

A 6-bit CRC next-state function (4 data bits per step), purely combinational. LSB-first (reflected) CRC with generator polynomial x^6 + x^5 + x^4 + x^3 + x + 1; the x^6 term is implied, and in reflected form the 6-bit constant is the bit-reverse of 6'h3B, i.e. 6'h37 (6'b110111). Start with r = `crc_in`. The 4 data bits are folded in one at a time, `data[0]` first and `data[3]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 5; then if f is 1, XOR r with the reflected constant. `crc_out` is the final value of r.

Worked example: crc_in = 6'b111011, data = 4'b1011 -> crc_out = 6'b000011.
