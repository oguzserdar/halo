Write a synthesizable Verilog module named `stage_9b0aaf`.

Ports:
- input  [8:0]  word
- output [3:0]  out

Combinational logic only. `out` is the 4-bit field `word[5:2]`: `out[0]` is `word[2]` and `out[3]` is `word[5]`. Worked example: word = 9'b101111111 gives out = 4'b1111.
