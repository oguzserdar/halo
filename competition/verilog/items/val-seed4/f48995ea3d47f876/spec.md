Write a synthesizable Verilog module named `stage_7b58d1`.

Ports:
- input  [11:0] x
- output [8:0]  y

There is no clock; the output follows the inputs combinationally. `y` is the 9-bit field `x[9:1]`: `y[0]` is `x[1]` and `y[8]` is `x[9]`. For instance, x = 12'b100101000000 gives y = 9'b010100000.
