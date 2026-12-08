Write a synthesizable Verilog module named `unit_d2c365`.

Ports:
- input  [8:0]  word
- input  [1:0]  field
- output [8:0]  out

There is no clock; the output follows the inputs combinationally. `out` equals `word` except in bits 5 down to 4, which hold `field` instead (`out[4]` is `field[0]`, `out[5]` is `field[1]`); every other bit of `out` is the same bit of `word`. For instance, word = 9'b111100010, field = 2'b01 gives out = 9'b111010010.
