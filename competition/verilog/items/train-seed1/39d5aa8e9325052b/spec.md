Write a synthesizable Verilog module named `path_16bc2a`.

Ports:
- input        clk
- input         rst_n
- input         load
- input         en
- input  [2:0]  d
- output        sout

Implement a parallel-to-serial converter of 3 bits. On each rising edge of `clk`, in priority order: reset (`rst_n` active low), load (`load` = 1 copies `d` into the register), shift (`en` = 1: every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost), with 0 entering at bit 2), else hold. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the register becomes 0 (so `sout` becomes 0). `sout` shows bit 0 of the register (the next bit to be shifted out), so after a load it carries `d[0]` first.

Worked example: An edge with `load` = 1 and `d` = 3'b111 makes `sout` = 1; the next 3 edges with `load` = 0 and `en` = 1 make `sout` = 1, 1, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
