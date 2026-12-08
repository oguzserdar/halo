Write a synthesizable Verilog module named `stage_53d3d6`.

Ports:
- input  [4:0]  lhs
- input  [4:0]  rhs
- output [4:0]  diff

Behaviour (purely combinational): interpret `lhs` and `rhs` as two's-complement signed 5-bit numbers (-16..15) and drive `diff` with the absolute value of their difference, |lhs - rhs|, as an unsigned number of 5 bits. The exact result always fits: it lies between 0 and 31. Example: lhs = -14, rhs = 1 gives diff = 15.
