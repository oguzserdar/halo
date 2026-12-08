Write a synthesizable Verilog module named `stage_873c53`.

Ports:
- input        clk
- input         srst_n
- input         capture
- input         step
- input  [2:0]  word
- output        bit_out

Implement a parallel-to-serial converter of 3 bits. On each rising edge of `clk`, in priority order: reset (`srst_n` active low), load (`capture` = 1 copies `word` into the register), shift (`step` = 1: every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 2 is lost), with 0 entering at bit 0), else hold. `srst_n` is a synchronous reset, active low: on a rising edge where it is active the register becomes 0 (so `bit_out` becomes 0). `bit_out` shows bit 2 of the register (the next bit to be shifted out), so after a load it carries `word[2]` first.

Worked example: An edge with `capture` = 1 and `word` = 3'b101 makes `bit_out` = 1; the next 3 edges with `capture` = 0 and `step` = 1 make `bit_out` = 0, 1, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
