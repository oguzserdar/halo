Write a synthesizable Verilog module named `core_ca80b9`.

Ports:
- input  [6:0]  a
- output [2:0]  q
- output        z

Combinational logic only. The 3-bit unsigned output `q` must hold the number of leading zeros of `a`: how many consecutive 0 bits there are starting from the most significant bit `a[6]` and going down before the first 1. When `a` is 0 the result is 7. Also drive `z` with 1 when `a` is 0 (every bit clear), and 0 otherwise. Worked example: a = 7'b0010000 -> q = 2.
