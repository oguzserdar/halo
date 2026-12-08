Write a synthesizable Verilog module named `barrel_rotate8`.

Ports:
- input  [7:0] data
- input  [2:0] amt
- input        dir
- output [7:0] y

Behaviour (purely combinational):
- When dir = 0, `y` is `data` rotated LEFT by `amt` positions (bits leaving at bit 7 re-enter at bit 0).
- When dir = 1, `y` is `data` rotated RIGHT by `amt` positions (bits leaving at bit 0 re-enter at bit 7).
- amt = 0 gives y = data in both directions. Example: data = 8'b1000_0001, amt = 1, dir = 0 gives y = 8'b0000_0011.
