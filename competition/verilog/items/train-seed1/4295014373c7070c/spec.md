Write a synthesizable Verilog module named `unit_5b53cb`.

Ports:
- input  [4:0]  x
- input  [4:0]  z
- output [4:0]  result

A combinational two's-complement signed subtractor with clamping. Interpret `x` and `z` as two's-complement signed 5-bit values and drive `result` with x - z, limited to the range -16..15 (values outside the range become the closest end of it). Worked example: -15 - 5 -> -16.
