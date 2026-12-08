Write a synthesizable Verilog module named `engine_8aa92e`.

Ports:
- input  [2:0]  sel
- input         enable_n
- output [7:0]  out

Combinational logic only. `enable_n` is an active-low enable. While enabled (enable_n = 0), drive `out` with a single 1 at bit position `sel` (read as unsigned, 0 to 7) and 0 everywhere else; while disabled (enable_n = 1) drive all 8 bits of `out` to 0. Worked example: enable_n = 0, sel = 4 -> out = 8'b00010000.
