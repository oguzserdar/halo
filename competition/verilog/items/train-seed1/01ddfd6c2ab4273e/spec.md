Write a synthesizable Verilog module named `path_86feae`.

Ports:
- input  [5:0]  word
- output [2:0]  count

Behaviour (purely combinational): `count` is the number of trailing zeros of `word`: how many consecutive 0 bits there are starting from the least significant bit `word[0]` and going up before the first 1. When `word` is 0 the result is 6. Example: word = 6'b100100 gives count = 2.
