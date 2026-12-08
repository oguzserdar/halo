Write a synthesizable Verilog module named `cell_66288d`.

Ports:
- input  [3:0]  addr
- input         ena
- output [15:0] lines

Combinational logic only. `ena` is an active-high enable. While enabled (ena = 1), drive `lines` with a single 1 at bit position `addr` (read as unsigned, 0 to 15) and 0 everywhere else; while disabled (ena = 0) drive all 16 bits of `lines` to 0. Worked example: ena = 1, addr = 11 -> lines = 16'b0000100000000000.
