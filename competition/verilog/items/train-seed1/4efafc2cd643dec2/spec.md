Write a synthesizable Verilog module named `path_63f9db`.

Ports:
- input  [5:0]  data
- input  [2:0]  amt
- output [5:0]  out

Behaviour (purely combinational): `out` is `data` shifted left by `amt` positions (a logical shift): zeros enter at the low (bit 0) end and bits moved past the other end are lost. Amounts of 6 or more give out = 0. `amt` is an unsigned amount from 0 to 7. Example: data = 6'b100001, amt = 5 gives out = 6'b100000.
