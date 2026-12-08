Write a synthesizable Verilog module named `unit_69b27c`.

Ports:
- input        clk
- input         srst
- input         enable
- input         bit_in
- output [6:0]  word

Sequential circuit (rising edge of `clk`, synchronous controls). `word` is a 7-bit register fed serially from `bit_in` at bit 0: when `enable` is 1, every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 6 is lost). `srst` is a synchronous reset, active high: on a rising edge where it is active, `word` becomes 0.

After a reset `word` = 7'b0000000; three edges with `enable` = 1 and `bit_in` = 1, 1, 1 give `word` = 7'b0000001, 7'b0000011, 7'b0000111.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
