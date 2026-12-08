Write a synthesizable Verilog module named `logic_3e1d05`.

Ports:
- input  [3:0]  x
- input  [3:0]  z
- output [3:0]  result

Behaviour (purely combinational): `result` = `x` - `z`, where both operands and the result are unsigned. When the exact result does not fit in 4 bits, `result` takes the nearest representable value (0 or 15) instead of wrapping around. Example: x = 3, z = 7 gives result = 0.
