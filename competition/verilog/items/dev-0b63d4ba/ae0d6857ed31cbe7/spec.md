Write a synthesizable Verilog module named `stage_d55286`.

Ports:
- input  [8:0]  a
- input  [8:0]  b
- output [8:0]  y

A combinational absolute-difference unit. `a` and `b` are unsigned (0 to 511). `y` is the larger operand minus the smaller one, as an unsigned number (0 to 511). Worked example: a = 93, b = 461 -> y = 368.
