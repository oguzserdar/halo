Write a synthesizable Verilog module named `cell_84f35e`.

Ports:
- input  [12:0] a
- output [1:0]  q

Behaviour (purely combinational): `q` is the 2-bit field `a[10:9]`: `q[0]` is `a[9]` and `q[1]` is `a[10]`. Example: a = 13'b1011111001100 gives q = 2'b11.
