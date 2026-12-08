Write a synthesizable Verilog module named `cell_b0dece`.

Ports:
- input  [12:0] word
- output [12:0] out

There is no clock; the output follows the inputs combinationally. `out` is the 9-bit field `word[11:3]` sign-extended to 13 bits: the low 9 bits of `out` are `word[11:3]` (`out[0]` is `word[3]`) and every higher bit of `out` copies `word[11]`. For instance, word = 13'b0110111100010 gives out = 13'b1111110111100.
