Write a synthesizable Verilog module named `core_776857`.

Ports:
- input  [9:0]  a
- input  [9:0]  b
- output [9:0]  y

A combinational absolute-difference unit. `a` and `b` are two's-complement signed (-512 to 511). `y` is the larger operand minus the smaller one, as an unsigned number (0 to 1023); `y` itself is unsigned although the operands are signed. Worked example: a = -357, b = 95 -> y = 452.
