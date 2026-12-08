Write a synthesizable Verilog module named `block_c29de1`.

Ports:
- input  [7:0]  x
- input  [2:0]  s
- output [7:0]  y

No clock; the output follows the inputs. `s` (unsigned, 0 to 7) selects the amount. `y` is `x` rotated right by `s` positions (bit (i + s) mod 8 of `x` becomes bit i of `y`); no bits are lost. Worked example: x = 8'b10111011, s = 6 -> y = 8'b11101110.
