Write a synthesizable Verilog module named `cell_a03c1c`.

Ports:
- input  [3:0]  x
- input  [3:0]  z
- output [3:0]  gap

Behaviour (purely combinational): interpret `x` and `z` as two's-complement signed 4-bit numbers (-8..7) and drive `gap` with the absolute value of their difference, |x - z|, as an unsigned number of 4 bits. The exact result always fits: it lies between 0 and 15. Example: x = -4, z = 5 gives gap = 9.
