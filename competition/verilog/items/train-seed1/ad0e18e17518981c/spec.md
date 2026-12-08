Write a synthesizable Verilog module named `engine_ebc217`.

Ports:
- input  [3:0]  word
- output [2:0]  count
- output        empty

Combinational logic only. The 3-bit unsigned output `count` must hold the number of leading zeros of `word`: how many consecutive 0 bits there are starting from the most significant bit `word[3]` and going down before the first 1. When `word` is 0 the result is 4. Also drive `empty` with 1 when `word` is 0 (every bit clear), and 0 otherwise. Worked example: word = 4'b0010 -> count = 2.
