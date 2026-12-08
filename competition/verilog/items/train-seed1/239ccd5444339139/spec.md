Write a synthesizable Verilog module named `block_b8702a`.

Ports:
- input  [4:0]  data
- input  [2:0]  amt
- output [4:0]  out

Behaviour (purely combinational): `out` is `data` shifted left by `amt` positions (a logical shift): zeros enter at the low (bit 0) end and bits moved past the other end are lost. Amounts of 5 or more give out = 0. `amt` is an unsigned amount from 0 to 7. Example: data = 5'b10011, amt = 3 gives out = 5'b11000.
