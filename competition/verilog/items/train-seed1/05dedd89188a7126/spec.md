Write a synthesizable Verilog module named `cell_09a7a4`.

Ports:
- input  [6:0]  word
- output [2:0]  count

Behaviour (purely combinational): `count` is the bit index (0 = least significant) of the most significant 1 bit of `word`, from 0 to 6. When `word` is 0 there is no such bit and the result is 0. Example: word = 7'b0011010 gives count = 4.
