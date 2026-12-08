Write a synthesizable Verilog module named `stage_cd6e02`.

Ports:
- input  [4:0]  x
- input  [4:0]  z
- output [4:0]  result
- output        clipped

A combinational unsigned subtractor with clamping. Interpret `x` and `z` as unsigned 5-bit values and drive `result` with x - z, limited to the range 0..31 (values outside the range become the closest end of it). `clipped` is 1 exactly when the result was clamped, else 0. Worked example: 3 - 7 -> 0.
