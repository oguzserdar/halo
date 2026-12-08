Write a synthesizable Verilog module named `core_3abc02`.

Ports:
- input  [8:0]  req
- output [3:0]  idx
- output        valid

Combinational priority logic over the 9 request bits of `req` (bit 0 is the least significant). The lowest-numbered set bit has priority. When some bit of `req` is 1, `valid` is 1 and `idx` is the bit position (0 to 8) of the lowest-numbered (least significant) 1 bit of `req`; all other 1 bits are ignored. If no bit of `req` is set, drive `valid` = 0 and `idx` = 0. For instance, req = 9'b000111111 produces idx = 0 and valid = 1.
