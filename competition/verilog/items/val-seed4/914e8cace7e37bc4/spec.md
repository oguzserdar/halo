Write a synthesizable Verilog module named `engine_c755b1`.

Ports:
- input  [7:0]  word
- output [7:0]  out

There is no clock; the output follows the inputs combinationally. `out` is the 4-bit field `word[5:2]` sign-extended to 8 bits: the low 4 bits of `out` are `word[5:2]` (`out[0]` is `word[2]`) and every higher bit of `out` copies `word[5]`. For instance, word = 8'b10101001 gives out = 8'b11111010.
