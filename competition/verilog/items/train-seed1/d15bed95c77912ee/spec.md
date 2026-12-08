Write a synthesizable Verilog module named `logic_7c9480`.

Ports:
- input  [4:0]  c
- input  [2:0]  d
- output [4:0]  y

Behaviour (purely combinational): compute one update step of a bitwise CRC register. LSB-first (reflected) CRC with generator polynomial x^5 + x^4 + x + 1; the x^5 term is implied, and in reflected form the 5-bit constant is the bit-reverse of 5'h13, i.e. 5'h19 (5'b11001). Start with r = `c`. The 3 data bits are folded in one at a time, `d[0]` first and `d[2]` last. For each data bit b: let f = r[0] XOR b; shift r right by one, dropping bit 0 and putting 0 in bit 4; then if f is 1, XOR r with the reflected constant. `y` is the final value of r.

Example: c = 5'b11011, d = 3'b111 gives y = 5'b11010.
