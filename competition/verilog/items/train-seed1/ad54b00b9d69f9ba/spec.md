Write a synthesizable Verilog module named `unit_291c93`.

Ports:
- input  [5:0]  x
- input  [5:0]  z
- output [5:0]  result

A combinational unsigned adder with clamping. Interpret `x` and `z` as unsigned 6-bit values and drive `result` with x + z, limited to the range 0..63 (values outside the range become the closest end of it). Worked example: 62 + 3 -> 63.
