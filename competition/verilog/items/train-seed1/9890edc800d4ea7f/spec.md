Write a synthesizable Verilog module named `unit_40eb2c`.

Ports:
- input  [5:0]  x
- input  [5:0]  z
- output [5:0]  result
- output        clipped

A combinational two's-complement signed subtractor with clamping. Interpret `x` and `z` as two's-complement signed 6-bit values and drive `result` with x - z, limited to the range -32..31 (values outside the range become the closest end of it). `clipped` is 1 exactly when the result was clamped, else 0. Worked example: -31 - 5 -> -32.
