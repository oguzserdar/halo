Write a synthesizable Verilog module named `stage_27eb1b`.

Ports:
- input  [6:0]  x
- input  [6:0]  z
- output [6:0]  result

Behaviour (purely combinational): `result` = `x` - `z`, where both operands and the result are unsigned. When the exact result does not fit in 7 bits, `result` takes the nearest representable value (0 or 127) instead of wrapping around. Example: x = 3, z = 7 gives result = 0.
