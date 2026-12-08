Write a synthesizable Verilog module named `unit_c1d92a`.

Ports:
- input  [11:0] a
- input  [11:0] b
- output [11:0] y

A combinational absolute-difference unit. `a` and `b` are unsigned (0 to 4095). `y` is the larger operand minus the smaller one, as an unsigned number (0 to 4095). Worked example: a = 940, b = 3365 -> y = 2425.
