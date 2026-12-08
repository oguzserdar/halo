Write a synthesizable Verilog module named `logic_315004`.

Ports:
- input        clk
- input         srst_n
- input         enable
- input         bit_in
- output [7:0]  word

Implement a shift register of 8 bits that shifts left and shows all its bits in parallel on `word`. On each rising edge of `clk` with `enable` = 1, every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 7 is lost), and the serial input `bit_in` enters at bit 0. With `enable` = 0 nothing changes. `srst_n` is a synchronous reset, active low: on a rising edge where it is active, `word` becomes 0.

Worked example: After a reset `word` = 8'b00000000; three edges with `enable` = 1 and `bit_in` = 1, 0, 1 give `word` = 8'b00000001, 8'b00000010, 8'b00000101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
