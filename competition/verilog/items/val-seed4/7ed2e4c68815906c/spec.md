Write a synthesizable Verilog module named `block_ad129e`.

Ports:
- input  [14:0] a
- output [5:0]  q

Behaviour (purely combinational): `q` is the 6-bit field `a[6:1]`: `q[0]` is `a[1]` and `q[5]` is `a[6]`. Example: a = 15'b110111001000001 gives q = 6'b100000.
