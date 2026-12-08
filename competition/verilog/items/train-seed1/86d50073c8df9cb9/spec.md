Write a synthesizable Verilog module named `unit_a451a3`.

Ports:
- input  [9:0]  a
- output [3:0]  q

Behaviour (purely combinational): `q` is the number of trailing zeros of `a`: how many consecutive 0 bits there are starting from the least significant bit `a[0]` and going up before the first 1. When `a` is 0 the result is 10. Example: a = 10'b0110000000 gives q = 7.
