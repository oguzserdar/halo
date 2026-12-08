Write a synthesizable Verilog module named `cell_11c077`.

Ports:
- input  [5:0]  x
- input  [5:0]  z
- output [5:0]  result
- output        clipped

Compute `x` + `z` on 6-bit unsigned numbers with saturation: a result above 63 is clamped to 63 and a result below 0 is clamped to 0; otherwise it is exact. `clipped` is 1 exactly when the result was clamped, else 0. No clock. For example, x = 62 and z = 3 produce result = 63.
