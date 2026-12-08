Write a synthesizable Verilog module named `core_4289dd`.

Ports:
- input  [11:0] word
- output [11:0] out

Combinational logic only. `out` is the 3-bit field `word[4:2]` sign-extended to 12 bits: the low 3 bits of `out` are `word[4:2]` (`out[0]` is `word[2]`) and every higher bit of `out` copies `word[4]`. Worked example: word = 12'b111001110100 gives out = 12'b111111111101.
