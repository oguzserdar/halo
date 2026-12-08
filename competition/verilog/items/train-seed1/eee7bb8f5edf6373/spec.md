Write a synthesizable Verilog module named `unit_667444`.

Ports:
- input  [9:0]  a
- output [3:0]  q
- output        z

Combinational logic only. The 4-bit unsigned output `q` must hold the number of leading zeros of `a`: how many consecutive 0 bits there are starting from the most significant bit `a[9]` and going down before the first 1. When `a` is 0 the result is 10. Also drive `z` with 1 when `a` is 0 (every bit clear), and 0 otherwise. Worked example: a = 10'b0001111111 -> q = 3.
