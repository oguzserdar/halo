Write a synthesizable Verilog module named `core_b89001`.

Ports:
- input  [3:0]  word
- output [1:0]  count
- output        empty

Behaviour (purely combinational): `count` is the bit index (0 = least significant) of the most significant 1 bit of `word`, from 0 to 3. When `word` is 0 there is no such bit and the result is 0. Also drive `empty` with 1 when `word` is 0 (every bit clear), and 0 otherwise. Example: word = 4'b0011 gives count = 1.
