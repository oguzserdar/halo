Write a synthesizable Verilog module named `core_3692aa`.

Ports:
- input  [3:0]  data
- input  [1:0]  amt
- output [3:0]  out

Behaviour (purely combinational): `out` is `data` shifted right by `amt` positions (a logical shift): zeros enter at the high (bit 3) end and bits moved past the other end are lost. `amt` is an unsigned amount from 0 to 3. Example: data = 4'b1001, amt = 1 gives out = 4'b0100.
