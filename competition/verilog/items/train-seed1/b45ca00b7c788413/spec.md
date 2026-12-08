Write a synthesizable Verilog module named `core_cb955f`.

Ports:
- input  [6:0]  x
- input  [2:0]  s
- output [6:0]  y

No clock; the output follows the inputs. `s` (unsigned, 0 to 7) selects the amount. `y` is `x`, read as a two's-complement number, shifted right by `s` positions (an arithmetic shift): every vacated high bit receives a copy of the sign bit `x[6]`, and bits shifted out of bit 0 are lost. Amounts of 7 or more fill all of `y` with the sign bit. Worked example: x = 7'b1001011, s = 6 -> y = 7'b1111111.
