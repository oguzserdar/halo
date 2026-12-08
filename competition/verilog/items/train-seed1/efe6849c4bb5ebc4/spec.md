Write a synthesizable Verilog module named `unit_b6b62e`.

Ports:
- input        clk
- input         rst_n
- input         en
- input         din
- output [4:0]  q

Implement a shift register of 5 bits that shifts right and shows all its bits in parallel on `q`. On each rising edge of `clk` with `en` = 1, every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost), and the serial input `din` enters at bit 4. With `en` = 0 nothing changes. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 0.

Worked example: After a reset `q` = 5'b00000; three edges with `en` = 1 and `din` = 1, 1, 1 give `q` = 5'b10000, 5'b11000, 5'b11100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
