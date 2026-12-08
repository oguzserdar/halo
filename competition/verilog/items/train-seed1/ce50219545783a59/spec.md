Write a synthesizable Verilog module named `logic_3489f2`.

Ports:
- input        clk
- input         srst_n
- input         capture
- input         step
- input  [3:0]  word
- output        bit_out

Sequential circuit, rising edge of `clk`, synchronous controls. A 4-bit internal register is loaded from `word` when `capture` is 1 and otherwise, when `step` is 1, shifted left (every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 3 is lost); a 0 enters at bit 0); a load takes precedence over a shift, and with neither the register holds. `bit_out` = register bit 3. `srst_n` is a synchronous reset, active low: on a rising edge where it is active the register becomes 0 (so `bit_out` becomes 0).

An edge with `capture` = 1 and `word` = 4'b1100 makes `bit_out` = 1; the next 4 edges with `capture` = 0 and `step` = 1 make `bit_out` = 1, 0, 0, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
