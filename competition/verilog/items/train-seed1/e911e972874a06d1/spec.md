Write a synthesizable Verilog module named `core_77f6b0`.

Ports:
- input        clk
- input         rst_n
- input         en
- input         din
- output [6:0]  q

Implement a shift register of 7 bits that shifts left and shows all its bits in parallel on `q`. On each rising edge of `clk` with `en` = 1, every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 6 is lost), and the serial input `din` enters at bit 0. With `en` = 0 nothing changes. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 0.

Worked example: After a reset `q` = 7'b0000000; three edges with `en` = 1 and `din` = 0, 0, 1 give `q` = 7'b0000000, 7'b0000000, 7'b0000001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
