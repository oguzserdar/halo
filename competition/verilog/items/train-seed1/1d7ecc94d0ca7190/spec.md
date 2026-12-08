Write a synthesizable Verilog module named `unit_c52704`.

Ports:
- input        clk
- input         clr
- input         ce
- input         ser_in
- output [2:0]  par_out

Sequential circuit (rising edge of `clk`, synchronous controls). `par_out` is a 3-bit register fed serially from `ser_in` at bit 0: when `ce` is 1, every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 2 is lost). `clr` is a synchronous reset, active high: on a rising edge where it is active, `par_out` becomes 0.

After a reset `par_out` = 3'b000; three edges with `ce` = 1 and `ser_in` = 0, 0, 1 give `par_out` = 3'b000, 3'b000, 3'b001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
