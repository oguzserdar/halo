Write a synthesizable Verilog module named `block_567b25`.

Ports:
- input  [5:0]  word
- output [2:0]  count

There is no clock; the outputs follow the input combinationally. Drive `count`, an unsigned number, with the number of leading zeros of `word`: how many consecutive 0 bits there are starting from the most significant bit `word[5]` and going down before the first 1. When `word` is 0 the result is 6. For instance, when word is 6'b001110, count is 2.
