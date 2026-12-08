Write a synthesizable Verilog module named `path_5c376c`.

Ports:
- input  [8:0]  x
- output [4:0]  y

Behaviour (purely combinational): `y` is the 5-bit field `x[5:1]`: `y[0]` is `x[1]` and `y[4]` is `x[5]`. Example: x = 9'b111011100 gives y = 5'b01110.
