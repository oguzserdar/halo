Write a synthesizable Verilog module named `unit_d404a9`.

Ports:
- input  [3:0]  a
- input  [3:0]  b
- output [3:0]  y

A combinational two's-complement signed subtractor with clamping. Interpret `a` and `b` as two's-complement signed 4-bit values and drive `y` with a - b, limited to the range -8..7 (values outside the range become the closest end of it). Worked example: -7 - 5 -> -8.
