Write a synthesizable Verilog module named `path_852244`.

Ports:
- input  [3:0]  x
- input  [3:0]  z
- output [3:0]  result
- output        clipped

Behaviour (purely combinational): `result` = `x` - `z`, where both operands and the result are unsigned. When the exact result does not fit in 4 bits, `result` takes the nearest representable value (0 or 15) instead of wrapping around. `clipped` is 1 exactly when the result was clamped, else 0. Example: x = 3, z = 7 gives result = 0.
