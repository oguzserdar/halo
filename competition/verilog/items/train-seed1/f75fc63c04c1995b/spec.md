Write a synthesizable Verilog module named `block_f78888`.

Ports:
- input  [7:0]  x
- input  [7:0]  z
- output [7:0]  result
- output        clipped

Behaviour (purely combinational): `result` = `x` + `z`, where both operands and the result are two's-complement signed. When the exact result does not fit in 8 bits, `result` takes the nearest representable value (-128 or 127) instead of wrapping around. `clipped` is 1 exactly when the result was clamped, else 0. Example: x = 126, z = 5 gives result = 127.
