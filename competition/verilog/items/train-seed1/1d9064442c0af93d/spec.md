Write a synthesizable Verilog module named `unit_0e56b4`.

Ports:
- input  [2:0]  x
- input         en
- output [7:0]  y

Combinational logic only. `en` is an active-high enable. While enabled (en = 1), drive `y` with a single 1 at bit position `x` (read as unsigned, 0 to 7) and 0 everywhere else; while disabled (en = 0) drive all 8 bits of `y` to 0. Worked example: en = 1, x = 4 -> y = 8'b00010000.
