Write a synthesizable Verilog module named `core_f66077`.

Ports:
- input  [15:0] word
- input  [12:0] field
- output [15:0] out

Combinational logic only. `out` equals `word` except in bits 13 down to 1, which hold `field` instead (`out[1]` is `field[0]`, `out[13]` is `field[12]`); every other bit of `out` is the same bit of `word`. Worked example: word = 16'b0011001011011100, field = 13'b0000101100110 gives out = 16'b0000001011001100.
