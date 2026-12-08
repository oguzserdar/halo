Write a synthesizable Verilog module named `stage_922eb2`.

Ports:
- input        clk
- input         clr
- input         ce
- input         ser_in
- output [6:0]  par_out

Sequential circuit (rising edge of `clk`, synchronous controls). `par_out` is a 7-bit register fed serially from `ser_in` at bit 6: when `ce` is 1, every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost). `clr` is a synchronous reset, active high: on a rising edge where it is active, `par_out` becomes 0.

After a reset `par_out` = 7'b0000000; three edges with `ce` = 1 and `ser_in` = 0, 0, 0 give `par_out` = 7'b0000000, 7'b0000000, 7'b0000000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
