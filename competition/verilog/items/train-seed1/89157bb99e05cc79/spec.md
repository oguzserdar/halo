Write a synthesizable Verilog module named `stage_11bdc8`.

Ports:
- input  [3:0]  word
- output [2:0]  count

Behaviour (purely combinational): `count` is the number of trailing zeros of `word`: how many consecutive 0 bits there are starting from the least significant bit `word[0]` and going up before the first 1. When `word` is 0 the result is 4. Example: word = 4'b1010 gives count = 1.
