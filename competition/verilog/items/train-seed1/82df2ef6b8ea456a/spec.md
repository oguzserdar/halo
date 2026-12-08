Write a synthesizable Verilog module named `stage_4bd3e1`.

Ports:
- input  [3:0]  x
- input  [3:0]  z
- output [3:0]  result
- output        clipped

Behaviour (purely combinational): `result` = `x` + `z`, where both operands and the result are two's-complement signed. When the exact result does not fit in 4 bits, `result` takes the nearest representable value (-8 or 7) instead of wrapping around. `clipped` is 1 exactly when the result was clamped, else 0. Example: x = 6, z = 5 gives result = 7.
