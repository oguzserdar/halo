Write a synthesizable Verilog module named `engine_a5d4a6`.

Ports:
- input  [3:0]  x
- input  [3:0]  z
- output [3:0]  result

Behaviour (purely combinational): `result` = `x` + `z`, where both operands and the result are unsigned. When the exact result does not fit in 4 bits, `result` takes the nearest representable value (0 or 15) instead of wrapping around. Example: x = 14, z = 3 gives result = 15.
