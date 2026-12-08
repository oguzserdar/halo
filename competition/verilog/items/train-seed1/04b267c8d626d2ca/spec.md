Write a synthesizable Verilog module named `path_7b1291`.

Ports:
- input  [6:0]  a
- input  [6:0]  b
- output [6:0]  y

A combinational two's-complement signed subtractor with clamping. Interpret `a` and `b` as two's-complement signed 7-bit values and drive `y` with a - b, limited to the range -64..63 (values outside the range become the closest end of it). Worked example: -63 - 5 -> -64.
