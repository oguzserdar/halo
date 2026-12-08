Write a synthesizable Verilog module named `core_e73761`.

Ports:
- input  [4:0]  a
- input  [2:0]  k
- output [4:0]  q

A combinational shift unit with no clock. `q` is `a` shifted right by `k` positions (a logical shift): zeros enter at the high (bit 4) end and bits moved past the other end are lost. Amounts of 5 or more give q = 0. Treat `k` as unsigned (0 to 7). For instance, a = 5'b10111 and k = 4 produce q = 5'b00001.
