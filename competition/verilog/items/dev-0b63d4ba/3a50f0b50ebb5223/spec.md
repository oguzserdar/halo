Write a synthesizable Verilog module named `logic_b85c59`.

Ports:
- input  [2:0]  x
- input  [2:0]  z
- output [2:0]  gap

A combinational absolute-difference unit. `x` and `z` are unsigned (0 to 7). `gap` is the larger operand minus the smaller one, as an unsigned number (0 to 7). Worked example: x = 2, z = 6 -> gap = 4.
