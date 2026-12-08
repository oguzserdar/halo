Write a synthesizable Verilog module named `logic_f2bd83`.

Ports:
- input  [4:0]  crc_in
- input  [1:0]  data
- output [4:0]  crc_out

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^5 + x^2 + 1; the x^5 term is implied, and in reflected form the 5-bit constant is the bit-reverse of 5'h5, i.e. 5'h14 (5'b10100). Start with r = `crc_in`. The 2 data bits are folded in one at a time, `data[0]` first and `data[1]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 4; then if f is 1, XOR r with the reflected constant. `crc_out` is the final value of r.

Example: crc_in = 5'b11101, data = 2'b11 gives crc_out = 5'b10011.
