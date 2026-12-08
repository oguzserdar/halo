Write a synthesizable Verilog module named `stage_ac9143`.

Ports:
- input  [5:0]  a
- input  [5:0]  b
- output [5:0]  y

Behaviour (purely combinational): `y` = `a` - `b`, where both operands and the result are two's-complement signed. When the exact result does not fit in 6 bits, `y` takes the nearest representable value (-32 or 31) instead of wrapping around. Example: a = -31, b = 5 gives y = -32.
