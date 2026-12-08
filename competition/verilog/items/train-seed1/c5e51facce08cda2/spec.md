Write a synthesizable Verilog module named `block_a5f357`.

Ports:
- input        clk
- input         reset
- input         ld
- input         shift
- input  [7:0]  data
- output        ser_out

Implement a parallel-to-serial converter of 8 bits. On each rising edge of `clk`, in priority order: reset (`reset` active high), load (`ld` = 1 copies `data` into the register), shift (`shift` = 1: every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost), with 0 entering at bit 7), else hold. `reset` is a synchronous reset, active high: on a rising edge where it is active the register becomes 0 (so `ser_out` becomes 0). `ser_out` shows bit 0 of the register (the next bit to be shifted out), so after a load it carries `data[0]` first.

Worked example: An edge with `ld` = 1 and `data` = 8'b10000011 makes `ser_out` = 1; the next 8 edges with `ld` = 0 and `shift` = 1 make `ser_out` = 1, 0, 0, 0, 0, 0, 1, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
