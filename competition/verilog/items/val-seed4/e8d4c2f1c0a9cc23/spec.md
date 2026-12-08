Write a synthesizable Verilog module named `logic_4c04e0`.

Ports:
- input  [13:0] word
- input  [1:0]  field
- output [13:0] out

There is no clock; the output follows the inputs combinationally. `out` equals `word` except in bits 4 down to 3, which hold `field` instead (`out[3]` is `field[0]`, `out[4]` is `field[1]`); every other bit of `out` is the same bit of `word`. For instance, word = 14'b10000000111111, field = 2'b01 gives out = 14'b10000000101111.
