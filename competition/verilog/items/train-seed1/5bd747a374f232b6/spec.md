Write a synthesizable Verilog module named `cell_a14ebd`.

Ports:
- input  [4:0]  x
- input  [4:0]  z
- output [4:0]  result
- output        clipped

Compute `x` - `z` on 5-bit two's-complement signed numbers with saturation: a result above 15 is clamped to 15 and a result below -16 is clamped to -16; otherwise it is exact. `clipped` is 1 exactly when the result was clamped, else 0. No clock. For example, x = -15 and z = 5 produce result = -16.
