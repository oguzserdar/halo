Write a synthesizable Verilog module named `engine_5473e0`.

Ports:
- input        clk
- input         clr_n
- input         wr
- input         ce
- input  [5:0]  par_in
- output        q

Implement a parallel-to-serial converter of 6 bits. On each rising edge of `clk`, in priority order: reset (`clr_n` active low), load (`wr` = 1 copies `par_in` into the register), shift (`ce` = 1: every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost), with 0 entering at bit 5), else hold. `clr_n` is a synchronous reset, active low: on a rising edge where it is active the register becomes 0 (so `q` becomes 0). `q` shows bit 0 of the register (the next bit to be shifted out), so after a load it carries `par_in[0]` first.

Worked example: An edge with `wr` = 1 and `par_in` = 6'b001001 makes `q` = 1; the next 6 edges with `wr` = 0 and `ce` = 1 make `q` = 0, 0, 1, 0, 0, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
