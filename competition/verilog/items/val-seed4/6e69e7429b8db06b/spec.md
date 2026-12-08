Write a synthesizable Verilog module named `stage_b989f9`.

Ports:
- input  [7:0]  word
- input  [4:0]  field
- output [7:0]  out

Behaviour (purely combinational): `out` equals `word` except in bits 6 down to 2, which hold `field` instead (`out[2]` is `field[0]`, `out[6]` is `field[4]`); every other bit of `out` is the same bit of `word`. Example: word = 8'b00001100, field = 5'b01101 gives out = 8'b00110100.
