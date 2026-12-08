Write a synthesizable Verilog module named `stage_210f7c`.

Ports:
- input  [7:0]  data
- output [3:0]  pos
- output        none

Behaviour (purely combinational): `pos` is the number of leading zeros of `data`: how many consecutive 0 bits there are starting from the most significant bit `data[7]` and going down before the first 1. When `data` is 0 the result is 8. Also drive `none` with 1 when `data` is 0 (every bit clear), and 0 otherwise. Example: data = 8'b00000101 gives pos = 5.
