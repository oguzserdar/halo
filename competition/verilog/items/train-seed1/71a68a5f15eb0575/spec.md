Write a synthesizable Verilog module named `unit_9263a2`.

Ports:
- input  [5:0]  c
- input  [2:0]  d
- output [5:0]  y

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^6 + x^5 + x^4 + x^3 + x^2 + x + 1; the x^6 term is implied, and in reflected form the 6-bit constant is the bit-reverse of 6'h3F, i.e. 6'h3F (6'b111111). Start with r = `c`. The 3 data bits are folded in one at a time, `d[0]` first and `d[2]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 5; then if f is 1, XOR r with the reflected constant. `y` is the final value of r.

Example: c = 6'b101011, d = 3'b000 gives y = 6'b110101.
