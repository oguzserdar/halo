Write a synthesizable Verilog module named `engine_7030f5`.

Ports:
- input  [6:0]  data
- output [2:0]  pos
- output        none

Behaviour (purely combinational): `pos` is the number of trailing zeros of `data`: how many consecutive 0 bits there are starting from the least significant bit `data[0]` and going up before the first 1. When `data` is 0 the result is 7. Also drive `none` with 1 when `data` is 0 (every bit clear), and 0 otherwise. Example: data = 7'b0111100 gives pos = 2.
