Write a synthesizable Verilog module named `core_02b47e`.

Ports:
- input  [3:0]  a
- input  [1:0]  k
- output [3:0]  q

A combinational shift unit with no clock. `q` is `a` rotated left by `k` positions (bit i of `a` becomes bit (i + k) mod 4 of `q`); no bits are lost. Treat `k` as unsigned (0 to 3). For instance, a = 4'b1101 and k = 3 produce q = 4'b1110.
