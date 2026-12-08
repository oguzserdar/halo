Write a synthesizable Verilog module named `cell_4aa5ba`.

Ports:
- input  [1:0]  x
- input         en_n
- output [3:0]  y

Behaviour (purely combinational): when `en_n` is 0, exactly one bit of `y` is 1, the bit whose position equals the unsigned value of `x` (bit 0 for x = 0, bit 3 for x = 3); when `en_n` is 1, `y` is all zeros. Example: en_n = 0, x = 2 gives y = 4'b0100.
