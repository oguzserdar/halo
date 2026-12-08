Write a synthesizable Verilog module named `logic_c9159d`.

Ports:
- input  [10:0] lhs
- input  [10:0] rhs
- output [10:0] diff

Behaviour (purely combinational): interpret `lhs` and `rhs` as unsigned 11-bit numbers (0..2047) and drive `diff` with the absolute value of their difference, |lhs - rhs|, as an unsigned number of 11 bits. The exact result always fits: it lies between 0 and 2047. Example: lhs = 1013, rhs = 1996 gives diff = 983.
