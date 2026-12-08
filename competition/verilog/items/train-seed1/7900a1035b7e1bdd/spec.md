Write a synthesizable Verilog module named `stage_bf00d3`.

Ports:
- input  [6:0]  word
- output [2:0]  count
- output        empty

Combinational logic only. The 3-bit unsigned output `count` must hold the bit index (0 = least significant) of the most significant 1 bit of `word`, from 0 to 6. When `word` is 0 there is no such bit and the result is 0. Also drive `empty` with 1 when `word` is 0 (every bit clear), and 0 otherwise. Worked example: word = 7'b0010000 -> count = 4.
