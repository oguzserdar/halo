Write a synthesizable Verilog module named `unit_a905dd`.

Ports:
- input  [13:0] a
- output [13:0] q

Combinational logic only. `q` is the 2-bit field `a[7:6]` sign-extended to 14 bits: the low 2 bits of `q` are `a[7:6]` (`q[0]` is `a[6]`) and every higher bit of `q` copies `a[7]`. Worked example: a = 14'b01011111000101 gives q = 14'b11111111111111.
