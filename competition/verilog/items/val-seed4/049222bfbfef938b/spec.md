Write a synthesizable Verilog module named `logic_d17907`.

Ports:
- input  [14:0] din
- output [14:0] dout

There is no clock; the output follows the inputs combinationally. `dout` is the 2-bit field `din[10:9]` sign-extended to 15 bits: the low 2 bits of `dout` are `din[10:9]` (`dout[0]` is `din[9]`) and every higher bit of `dout` copies `din[10]`. For instance, din = 15'b010111000011100 gives dout = 15'b111111111111111.
