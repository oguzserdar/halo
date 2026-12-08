Write a synthesizable Verilog module named `engine_7a08a4`.

Ports:
- input  [6:0]  word
- output [2:0]  count

There is no clock; the outputs follow the input combinationally. Drive `count`, an unsigned number, with the number of leading zeros of `word`: how many consecutive 0 bits there are starting from the most significant bit `word[6]` and going down before the first 1. When `word` is 0 the result is 7. For instance, when word is 7'b0010001, count is 2.
