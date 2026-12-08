Write a synthesizable Verilog module named `unit_f5ea48`.

Ports:
- input        clk
- input         clr_n
- input         ce
- input         ser_in
- output [3:0]  par_out

Sequential circuit (rising edge of `clk`, synchronous controls). `par_out` is a 4-bit register fed serially from `ser_in` at bit 0: when `ce` is 1, every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 3 is lost). `clr_n` is a synchronous reset, active low: on a rising edge where it is active, `par_out` becomes 0.

After a reset `par_out` = 4'b0000; three edges with `ce` = 1 and `ser_in` = 1, 1, 0 give `par_out` = 4'b0001, 4'b0011, 4'b0110.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
