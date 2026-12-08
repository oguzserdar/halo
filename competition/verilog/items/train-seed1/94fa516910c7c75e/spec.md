Write a synthesizable Verilog module named `core_fec593`.

Ports:
- input        clk
- input         srst_n
- input         enable
- input         bit_in
- output [5:0]  word

Implement a shift register of 6 bits that shifts right and shows all its bits in parallel on `word`. On each rising edge of `clk` with `enable` = 1, every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost), and the serial input `bit_in` enters at bit 5. With `enable` = 0 nothing changes. `srst_n` is a synchronous reset, active low: on a rising edge where it is active, `word` becomes 0.

Worked example: After a reset `word` = 6'b000000; three edges with `enable` = 1 and `bit_in` = 0, 0, 0 give `word` = 6'b000000, 6'b000000, 6'b000000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
