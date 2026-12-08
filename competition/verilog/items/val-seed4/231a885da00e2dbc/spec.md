Write a synthesizable Verilog module named `logic_3ac933`.

Ports:
- input  [7:0]  word
- output [7:0]  out

Behaviour (purely combinational): `out` is the 4-bit field `word[6:3]` sign-extended to 8 bits: the low 4 bits of `out` are `word[6:3]` (`out[0]` is `word[3]`) and every higher bit of `out` copies `word[6]`. Example: word = 8'b01010001 gives out = 8'b11111010.
