Write a synthesizable Verilog module named `cell_0da4a8`.

Ports:
- input  [4:0]  req
- output [2:0]  idx
- output        valid

Combinational priority logic over the 5 request bits of `req` (bit 0 is the least significant). The lowest-numbered set bit has priority. When some bit of `req` is 1, `valid` is 1 and `idx` is the bit position (0 to 4) of the lowest-numbered (least significant) 1 bit of `req`; all other 1 bits are ignored. If no bit of `req` is set, drive `valid` = 0 and `idx` = 0. For instance, req = 5'b11110 produces idx = 1 and valid = 1.
