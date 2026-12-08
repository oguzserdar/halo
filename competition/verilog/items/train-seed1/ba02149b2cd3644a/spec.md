Write a synthesizable Verilog module named `block_a667dd`.

Ports:
- input  [4:0]  x
- input  [2:0]  s
- output [4:0]  y

Behaviour (purely combinational): `y` is `x` rotated left by `s` positions (bit i of `x` becomes bit (i + s) mod 5 of `y`); no bits are lost. Amounts of 5 or more rotate by `s` - 5. `s` is an unsigned amount from 0 to 7. Example: x = 5'b11011, s = 1 gives y = 5'b10111.
