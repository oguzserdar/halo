Write a synthesizable Verilog module named `engine_1082fd`.

Ports:
- input        clk
- input         srst_n
- input         capture
- input         step
- input  [3:0]  word
- output        bit_out

Sequential circuit, rising edge of `clk`, synchronous controls. A 4-bit internal register is loaded from `word` when `capture` is 1 and otherwise, when `step` is 1, shifted right (every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost); a 0 enters at bit 3); a load takes precedence over a shift, and with neither the register holds. `bit_out` = register bit 0. `srst_n` is a synchronous reset, active low: on a rising edge where it is active the register becomes 0 (so `bit_out` becomes 0).

An edge with `capture` = 1 and `word` = 4'b0011 makes `bit_out` = 1; the next 4 edges with `capture` = 0 and `step` = 1 make `bit_out` = 1, 0, 0, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
