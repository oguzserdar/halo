Write a synthesizable Verilog module named `block_152faf`.

Ports:
- input        clk
- input         rst_n
- input         en
- input         din
- output [2:0]  q

Sequential circuit (rising edge of `clk`, synchronous controls). `q` is a 3-bit register fed serially from `din` at bit 0: when `en` is 1, every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 2 is lost). `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 0.

After a reset `q` = 3'b000; three edges with `en` = 1 and `din` = 0, 1, 0 give `q` = 3'b000, 3'b001, 3'b010.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
