Write a synthesizable Verilog module named `engine_535216`.

Ports:
- input  [13:0] din
- output [13:0] dout

Combinational logic only. `dout` is the 10-bit field `din[11:2]` sign-extended to 14 bits: the low 10 bits of `dout` are `din[11:2]` (`dout[0]` is `din[2]`) and every higher bit of `dout` copies `din[11]`. Worked example: din = 14'b11100101100000 gives dout = 14'b11111001011000.
