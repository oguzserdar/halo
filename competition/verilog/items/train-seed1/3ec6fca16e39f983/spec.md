Write a synthesizable Verilog module named `engine_bde525`.

Ports:
- input        clk
- input         reset
- input         shift
- input         sin
- output [3:0]  data

Implement a shift register of 4 bits that shifts left and shows all its bits in parallel on `data`. On each rising edge of `clk` with `shift` = 1, every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 3 is lost), and the serial input `sin` enters at bit 0. With `shift` = 0 nothing changes. `reset` is a synchronous reset, active high: on a rising edge where it is active, `data` becomes 0.

Worked example: After a reset `data` = 4'b0000; three edges with `shift` = 1 and `sin` = 1, 0, 0 give `data` = 4'b0001, 4'b0010, 4'b0100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
