Write a synthesizable Verilog module named `cell_ca3ee0`.

Ports:
- input  [14:0] word
- input  [1:0]  field
- output [14:0] out

There is no clock; the output follows the inputs combinationally. `out` equals `word` except in bits 12 down to 11, which hold `field` instead (`out[11]` is `field[0]`, `out[12]` is `field[1]`); every other bit of `out` is the same bit of `word`. For instance, word = 15'b000111110010100, field = 2'b00 gives out = 15'b000011110010100.
