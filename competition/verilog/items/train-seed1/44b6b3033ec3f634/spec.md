Write a synthesizable Verilog module named `stage_74c35f`.

Ports:
- input  [5:0]  a
- input  [2:0]  k
- output [5:0]  q

No clock; the output follows the inputs. `k` (unsigned, 0 to 7) selects the amount. `q` is `a` rotated right by `k` positions (bit (i + k) mod 6 of `a` becomes bit i of `q`); no bits are lost. Amounts of 6 or more rotate by `k` - 6. Worked example: a = 6'b101011, k = 3 -> q = 6'b011101.
