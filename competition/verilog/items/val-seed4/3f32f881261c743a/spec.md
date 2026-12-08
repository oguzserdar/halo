Write a synthesizable Verilog module named `block_97f2bb`.

Ports:
- input  [11:0] word
- output [11:0] out

Behaviour (purely combinational): `out` is the 8-bit field `word[9:2]` sign-extended to 12 bits: the low 8 bits of `out` are `word[9:2]` (`out[0]` is `word[2]`) and every higher bit of `out` copies `word[9]`. Example: word = 12'b011100101100 gives out = 12'b111111001011.
