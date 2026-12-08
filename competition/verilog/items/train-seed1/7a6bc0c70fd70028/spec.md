Write a synthesizable Verilog module named `block_cba531`.

Ports:
- input  [6:0]  x
- input  [6:0]  z
- output [6:0]  result
- output        clipped

Behaviour (purely combinational): `result` = `x` - `z`, where both operands and the result are two's-complement signed. When the exact result does not fit in 7 bits, `result` takes the nearest representable value (-64 or 63) instead of wrapping around. `clipped` is 1 exactly when the result was clamped, else 0. Example: x = -63, z = 5 gives result = -64.
