Write a synthesizable Verilog module named `core_06f2c0`.

Ports:
- input  [3:0]  a
- input  [1:0]  k
- output [3:0]  q

No clock; the output follows the inputs. `k` (unsigned, 0 to 3) selects the amount. `q` is `a` shifted left by `k` positions (a logical shift): zeros enter at the low (bit 0) end and bits moved past the other end are lost. Worked example: a = 4'b1101, k = 2 -> q = 4'b0100.
