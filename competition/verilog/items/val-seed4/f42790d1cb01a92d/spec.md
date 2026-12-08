Write a synthesizable Verilog module named `logic_c10bc9`.

Ports:
- input  [8:0]  word
- input  [4:0]  field
- output [8:0]  out

Behaviour (purely combinational): `out` equals `word` except in bits 6 down to 2, which hold `field` instead (`out[2]` is `field[0]`, `out[6]` is `field[4]`); every other bit of `out` is the same bit of `word`. Example: word = 9'b100010101, field = 5'b01000 gives out = 9'b100100001.
