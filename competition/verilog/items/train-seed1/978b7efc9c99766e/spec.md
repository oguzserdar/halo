Write a synthesizable Verilog module named `path_f7dc3b`.

Ports:
- input  [3:0]  a
- input  [3:0]  b
- output [3:0]  y
- output        sat

Behaviour (purely combinational): `y` = `a` - `b`, where both operands and the result are two's-complement signed. When the exact result does not fit in 4 bits, `y` takes the nearest representable value (-8 or 7) instead of wrapping around. `sat` is 1 exactly when the result was clamped, else 0. Example: a = -7, b = 5 gives y = -8.
