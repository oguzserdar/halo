Write a synthesizable Verilog module named `unit_c1a757`.

Ports:
- input  [4:0]  x
- input  [4:0]  z
- output [4:0]  result
- output        clipped

A combinational two's-complement signed adder with clamping. Interpret `x` and `z` as two's-complement signed 5-bit values and drive `result` with x + z, limited to the range -16..15 (values outside the range become the closest end of it). `clipped` is 1 exactly when the result was clamped, else 0. Worked example: 14 + 5 -> 15.
