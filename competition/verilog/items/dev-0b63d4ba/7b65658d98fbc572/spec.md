Write a synthesizable Verilog module named `core_930847`.

Ports:
- input  [3:0]  lhs
- input  [3:0]  rhs
- output [3:0]  diff

Behaviour (purely combinational): interpret `lhs` and `rhs` as unsigned 4-bit numbers (0..15) and drive `diff` with the absolute value of their difference, |lhs - rhs|, as an unsigned number of 4 bits. The exact result always fits: it lies between 0 and 15. Example: lhs = 1, rhs = 14 gives diff = 13.
