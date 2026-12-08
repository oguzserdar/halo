Write a synthesizable Verilog module named `logic_70865b`.

Ports:
- input        clk
- input         rst_n
- input         en
- input         din
- output [7:0]  q

Implement a shift register of 8 bits that shifts right and shows all its bits in parallel on `q`. On each rising edge of `clk` with `en` = 1, every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost), and the serial input `din` enters at bit 7. With `en` = 0 nothing changes. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 0.

Worked example: After a reset `q` = 8'b00000000; three edges with `en` = 1 and `din` = 0, 1, 0 give `q` = 8'b00000000, 8'b10000000, 8'b01000000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
