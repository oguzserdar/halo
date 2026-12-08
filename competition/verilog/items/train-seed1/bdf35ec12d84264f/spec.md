Write a synthesizable Verilog module named `engine_2427b5`.

Ports:
- input  [6:0]  data
- input  [2:0]  amt
- output [6:0]  out

No clock; the output follows the inputs. `amt` (unsigned, 0 to 7) selects the amount. `out` is `data` shifted left by `amt` positions (a logical shift): zeros enter at the low (bit 0) end and bits moved past the other end are lost. Amounts of 7 or more give out = 0. Worked example: data = 7'b1101101, amt = 1 -> out = 7'b1011010.
