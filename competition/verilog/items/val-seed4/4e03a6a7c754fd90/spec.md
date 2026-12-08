Write a synthesizable Verilog module named `logic_7c76fc`.

Ports:
- input  [13:0] word
- output [8:0]  out

Combinational logic only. `out` is the 9-bit field `word[12:4]`: `out[0]` is `word[4]` and `out[8]` is `word[12]`. Worked example: word = 14'b01000101111110 gives out = 9'b100010111.
