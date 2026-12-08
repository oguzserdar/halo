Write a synthesizable Verilog module named `stage_b3361f`.

Ports:
- input  [3:0]  a
- output [2:0]  q

Behaviour (purely combinational): `q` is the number of leading zeros of `a`: how many consecutive 0 bits there are starting from the most significant bit `a[3]` and going down before the first 1. When `a` is 0 the result is 4. Example: a = 4'b0010 gives q = 2.
