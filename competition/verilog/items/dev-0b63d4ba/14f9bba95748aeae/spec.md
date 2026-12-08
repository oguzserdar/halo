Write a synthesizable Verilog module named `block_f8c6ee`.

Ports:
- input  [6:0]  lhs
- input  [6:0]  rhs
- output [6:0]  diff

Behaviour (purely combinational): interpret `lhs` and `rhs` as unsigned 7-bit numbers (0..127) and drive `diff` with the absolute value of their difference, |lhs - rhs|, as an unsigned number of 7 bits. The exact result always fits: it lies between 0 and 127. Example: lhs = 18, rhs = 111 gives diff = 93.
