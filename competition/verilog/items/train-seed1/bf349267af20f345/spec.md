Write a synthesizable Verilog module named `logic_6f87f2`.

Ports:
- input  [4:0]  x
- input  [4:0]  z
- output [4:0]  result

Compute `x` + `z` on 5-bit unsigned numbers with saturation: a result above 31 is clamped to 31 and a result below 0 is clamped to 0; otherwise it is exact. No clock. For example, x = 30 and z = 3 produce result = 31.
