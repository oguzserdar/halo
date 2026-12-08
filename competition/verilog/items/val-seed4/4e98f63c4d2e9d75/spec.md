Write a synthesizable Verilog module named `block_9e65a6`.

Ports:
- input  [7:0]  x
- output [4:0]  y

Behaviour (purely combinational): `y` is the 5-bit field `x[5:1]`: `y[0]` is `x[1]` and `y[4]` is `x[5]`. Example: x = 8'b00100101 gives y = 5'b10010.
