Write a synthesizable Verilog module named `core_0e7bf7`.

Ports:
- input  [7:0]  x
- input  [2:0]  s
- output [7:0]  y

A combinational shift unit with no clock. `y` is `x` shifted right by `s` positions (a logical shift): zeros enter at the high (bit 7) end and bits moved past the other end are lost. Treat `s` as unsigned (0 to 7). For instance, x = 8'b10110001 and s = 1 produce y = 8'b01011000.
