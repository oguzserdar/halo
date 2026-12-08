Write a synthesizable Verilog module named `signed_cmp8`.

Ports:
- input  [7:0] a
- input  [7:0] b
- output       lt
- output       eq
- output       gt

Behaviour (purely combinational): treat `a` and `b` as two's-complement signed 8-bit numbers (-128..127).
- lt = 1 when a < b, eq = 1 when a == b, gt = 1 when a > b. Exactly one of the three is 1 for any input.
- Example: a = 8'hFF (-1), b = 8'h01 (+1) gives lt = 1, eq = 0, gt = 0.
