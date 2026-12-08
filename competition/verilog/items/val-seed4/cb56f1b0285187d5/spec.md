Write a synthesizable Verilog module named `cell_38abdc`.

Ports:
- input  [9:0]  a
- output [9:0]  q

There is no clock; the output follows the inputs combinationally. `q` is the 6-bit field `a[8:3]` sign-extended to 10 bits: the low 6 bits of `q` are `a[8:3]` (`q[0]` is `a[3]`) and every higher bit of `q` copies `a[8]`. For instance, a = 10'b1110101011 gives q = 10'b1111110101.
