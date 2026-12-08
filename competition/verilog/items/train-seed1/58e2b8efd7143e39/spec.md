Write a synthesizable Verilog module named `engine_d53b11`.

Ports:
- input  [5:0]  x
- input  [2:0]  s
- output [5:0]  y

No clock; the output follows the inputs. `s` (unsigned, 0 to 7) selects the amount. `y` is `x`, read as a two's-complement number, shifted right by `s` positions (an arithmetic shift): every vacated high bit receives a copy of the sign bit `x[5]`, and bits shifted out of bit 0 are lost. Amounts of 6 or more fill all of `y` with the sign bit. Worked example: x = 6'b111111, s = 5 -> y = 6'b111111.
