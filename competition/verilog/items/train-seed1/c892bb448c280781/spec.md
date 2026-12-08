Write a synthesizable Verilog module named `logic_e3021e`.

Ports:
- input  [3:0]  x
- output [1:0]  y
- output        zero

Behaviour (purely combinational): `y` is the bit index (0 = least significant) of the least significant 1 bit of `x`, from 0 to 3. When `x` is 0 there is no such bit and the result is 0. Also drive `zero` with 1 when `x` is 0 (every bit clear), and 0 otherwise. Example: x = 4'b1100 gives y = 2.
