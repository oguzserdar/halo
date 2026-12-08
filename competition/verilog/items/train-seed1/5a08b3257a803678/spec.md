Write a synthesizable Verilog module named `stage_58f538`.

Ports:
- input  [6:0]  a
- input  [2:0]  k
- output [6:0]  q

No clock; the output follows the inputs. `k` (unsigned, 0 to 7) selects the amount. `q` is `a` rotated left by `k` positions (bit i of `a` becomes bit (i + k) mod 7 of `q`); no bits are lost. Amounts of 7 or more rotate by `k` - 7. Worked example: a = 7'b1100001, k = 5 -> q = 7'b0111000.
