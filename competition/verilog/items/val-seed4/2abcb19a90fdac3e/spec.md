Write a synthesizable Verilog module named `core_dbbb59`.

Ports:
- input  [13:0] din
- output [2:0]  dout

Combinational logic only. `dout` is the 3-bit field `din[3:1]`: `dout[0]` is `din[1]` and `dout[2]` is `din[3]`. Worked example: din = 14'b00000101110100 gives dout = 3'b010.
