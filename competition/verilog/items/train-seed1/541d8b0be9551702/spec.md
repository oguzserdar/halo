Write a synthesizable Verilog module named `logic_0f8aef`.

Ports:
- input  [6:0]  a
- input  [6:0]  b
- output [6:0]  y
- output        sat

A combinational two's-complement signed adder with clamping. Interpret `a` and `b` as two's-complement signed 7-bit values and drive `y` with a + b, limited to the range -64..63 (values outside the range become the closest end of it). `sat` is 1 exactly when the result was clamped, else 0. Worked example: 62 + 5 -> 63.
