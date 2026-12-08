Write a synthesizable Verilog module named `block_a18965`.

Ports:
- input        clk
- input         reset
- input         shift
- input         sin
- output [4:0]  data

Behaviour: a 5-bit serial-in, parallel-out shift register; its contents are the output `data`. `reset` is a synchronous reset, active high: on a rising edge where it is active, `data` becomes 0. Otherwise, on a rising edge of `clk` where `shift` is 1, every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost) and bit 4 takes `sin`; when `shift` is 0 the register holds.

Example: After a reset `data` = 5'b00000; three edges with `shift` = 1 and `sin` = 0, 1, 0 give `data` = 5'b00000, 5'b10000, 5'b01000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
