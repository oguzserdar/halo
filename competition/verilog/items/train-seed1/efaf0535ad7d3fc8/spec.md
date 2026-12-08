Write a synthesizable Verilog module named `cell_e59bb9`.

Ports:
- input  [4:0]  a
- input  [4:0]  b
- output [4:0]  y

Compute `a` + `b` on 5-bit two's-complement signed numbers with saturation: a result above 15 is clamped to 15 and a result below -16 is clamped to -16; otherwise it is exact. No clock. For example, a = 14 and b = 5 produce y = 15.
