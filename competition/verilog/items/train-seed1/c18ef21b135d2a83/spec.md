Write a synthesizable Verilog module named `logic_5fc0c1`.

Ports:
- input  [5:0]  crc_in
- input         data
- output [5:0]  crc_out

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^6 + x^5 + x^3 + x + 1; the x^6 term is implied, and in reflected form the 6-bit constant is the bit-reverse of 6'h2B, i.e. 6'h35 (6'b110101). Start with r = `crc_in`. The single data bit `data` is folded in once. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 5; then if f is 1, XOR r with the reflected constant. `crc_out` is the final value of r.

Example: crc_in = 6'b101011, data = 1'b0 gives crc_out = 6'b100000.
