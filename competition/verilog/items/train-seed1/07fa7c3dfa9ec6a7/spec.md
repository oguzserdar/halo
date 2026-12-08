Write a synthesizable Verilog module named `unit_8d87cc`.

Ports:
- input  [3:0]  a
- input  [1:0]  k
- output [3:0]  q

A combinational shift unit with no clock. `q` is `a` rotated right by `k` positions (bit (i + k) mod 4 of `a` becomes bit i of `q`); no bits are lost. Treat `k` as unsigned (0 to 3). For instance, a = 4'b1111 and k = 2 produce q = 4'b1111.
