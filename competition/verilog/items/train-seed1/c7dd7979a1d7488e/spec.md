Write a synthesizable Verilog module named `engine_e51928`.

Ports:
- input  [7:0]  a
- input  [7:0]  b
- output [7:0]  y

A combinational unsigned subtractor with clamping. Interpret `a` and `b` as unsigned 8-bit values and drive `y` with a - b, limited to the range 0..255 (values outside the range become the closest end of it). Worked example: 3 - 7 -> 0.
