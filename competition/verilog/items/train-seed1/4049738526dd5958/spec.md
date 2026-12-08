Write a synthesizable Verilog module named `engine_255734`.

Ports:
- input  [1:0]  addr
- input         ena
- output [3:0]  lines

Decode the unsigned 2-bit value on `addr` into 4 output lines: `lines`[i] is 1 exactly when `ena` = 1 and addr == i. The enable `ena` is active high; with it at 0 every bit of `lines` is 0. No clock. For instance, addr = 1 with ena = 1 produces lines = 4'b0010.
