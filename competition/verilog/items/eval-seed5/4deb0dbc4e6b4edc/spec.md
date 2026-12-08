Write a synthesizable Verilog module named `block_cdc593`.

Ports:
- input  [9:0]  lhs
- input  [9:0]  rhs
- output [9:0]  diff

A combinational absolute-difference unit. `lhs` and `rhs` are unsigned (0 to 1023). `diff` is the larger operand minus the smaller one, as an unsigned number (0 to 1023). Worked example: lhs = 172, rhs = 1010 -> diff = 838.
