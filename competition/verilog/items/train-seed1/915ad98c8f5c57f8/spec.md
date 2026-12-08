Write a synthesizable Verilog module named `block_3d1165`.

Ports:
- input        clk
- input         clr
- input         ce
- input         ser_in
- output [7:0]  par_out

Behaviour: a 8-bit serial-in, parallel-out shift register; its contents are the output `par_out`. `clr` is a synchronous reset, active high: on a rising edge where it is active, `par_out` becomes 0. Otherwise, on a rising edge of `clk` where `ce` is 1, every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 7 is lost) and bit 0 takes `ser_in`; when `ce` is 0 the register holds.

Example: After a reset `par_out` = 8'b00000000; three edges with `ce` = 1 and `ser_in` = 1, 1, 0 give `par_out` = 8'b00000001, 8'b00000011, 8'b00000110.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
