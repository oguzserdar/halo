Write a synthesizable Verilog module named `logic_d3adad`.

Ports:
- input  [3:0]  x
- input  [3:0]  z
- output [3:0]  result

Compute `x` + `z` on 4-bit two's-complement signed numbers with saturation: a result above 7 is clamped to 7 and a result below -8 is clamped to -8; otherwise it is exact. No clock. For example, x = 6 and z = 5 produce result = 7.
