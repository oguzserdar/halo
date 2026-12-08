Write a synthesizable Verilog module named `core_4d9650`.

Ports:
- input  [15:0] a
- output [15:0] q

There is no clock; the output follows the inputs combinationally. `q` is the 2-bit field `a[3:2]` sign-extended to 16 bits: the low 2 bits of `q` are `a[3:2]` (`q[0]` is `a[2]`) and every higher bit of `q` copies `a[3]`. For instance, a = 16'b0100100110001100 gives q = 16'b1111111111111111.
