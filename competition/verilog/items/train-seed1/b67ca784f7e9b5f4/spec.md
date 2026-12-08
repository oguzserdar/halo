Write a synthesizable Verilog module named `core_8eb0f8`.

Ports:
- input  [5:0]  data
- input  [2:0]  amt
- output [5:0]  out

No clock; the output follows the inputs. `amt` (unsigned, 0 to 7) selects the amount. `out` is `data` rotated left by `amt` positions (bit i of `data` becomes bit (i + amt) mod 6 of `out`); no bits are lost. Amounts of 6 or more rotate by `amt` - 6. Worked example: data = 6'b101101, amt = 2 -> out = 6'b110110.
