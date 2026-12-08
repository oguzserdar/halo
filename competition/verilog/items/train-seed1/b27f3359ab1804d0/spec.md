Write a synthesizable Verilog module named `stage_a7a396`.

Ports:
- input        clk
- input         srst
- input         enable
- input         bit_in
- output [2:0]  word

Implement a shift register of 3 bits that shifts right and shows all its bits in parallel on `word`. On each rising edge of `clk` with `enable` = 1, every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost), and the serial input `bit_in` enters at bit 2. With `enable` = 0 nothing changes. `srst` is a synchronous reset, active high: on a rising edge where it is active, `word` becomes 0.

Worked example: After a reset `word` = 3'b000; three edges with `enable` = 1 and `bit_in` = 1, 0, 1 give `word` = 3'b100, 3'b010, 3'b101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
