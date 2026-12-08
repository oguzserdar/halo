Write a synthesizable Verilog module named `cell_397e52`.

Ports:
- input  [9:0]  din
- output [9:0]  dout

There is no clock; the output follows the inputs combinationally. `dout` is the 4-bit field `din[7:4]` sign-extended to 10 bits: the low 4 bits of `dout` are `din[7:4]` (`dout[0]` is `din[4]`) and every higher bit of `dout` copies `din[7]`. For instance, din = 10'b1111001000 gives dout = 10'b1111111100.
