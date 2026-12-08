Write a synthesizable Verilog module named `engine_d563d5`.

Ports:
- input  [6:0]  x
- input  [6:0]  z
- output [6:0]  result
- output        clipped

Behaviour (purely combinational): `result` = `x` + `z`, where both operands and the result are unsigned. When the exact result does not fit in 7 bits, `result` takes the nearest representable value (0 or 127) instead of wrapping around. `clipped` is 1 exactly when the result was clamped, else 0. Example: x = 126, z = 3 gives result = 127.
