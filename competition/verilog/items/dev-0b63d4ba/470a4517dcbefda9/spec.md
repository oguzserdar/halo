Write a synthesizable Verilog module named `engine_2ad659`.

Ports:
- input  [6:0]  a
- input  [6:0]  b
- output [6:0]  y

Behaviour (purely combinational): interpret `a` and `b` as two's-complement signed 7-bit numbers (-64..63) and drive `y` with the absolute value of their difference, |a - b|, as an unsigned number of 7 bits. The exact result always fits: it lies between 0 and 127. Example: a = -26, b = 2 gives y = 28.
