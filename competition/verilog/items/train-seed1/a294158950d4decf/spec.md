Write a synthesizable Verilog module named `stage_b655e4`.

Ports:
- input  [4:0]  x
- input  [2:0]  s
- output [4:0]  y

No clock; the output follows the inputs. `s` (unsigned, 0 to 7) selects the amount. `y` is `x`, read as a two's-complement number, shifted right by `s` positions (an arithmetic shift): every vacated high bit receives a copy of the sign bit `x[4]`, and bits shifted out of bit 0 are lost. Amounts of 5 or more fill all of `y` with the sign bit. Worked example: x = 5'b11111, s = 3 -> y = 5'b11111.
