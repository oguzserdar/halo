Write a synthesizable Verilog module named `unit_9d6bf0`.

Ports:
- input  [7:0]  x
- input  [7:0]  z
- output [7:0]  gap

A combinational absolute-difference unit. `x` and `z` are unsigned (0 to 255). `gap` is the larger operand minus the smaller one, as an unsigned number (0 to 255). Worked example: x = 43, z = 153 -> gap = 110.
