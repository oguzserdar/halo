Write a synthesizable Verilog module named `core_754976`.

Ports:
- input        clk
- input         rst
- input         en
- input         din
- output [5:0]  q

Implement a shift register of 6 bits that shifts right and shows all its bits in parallel on `q`. On each rising edge of `clk` with `en` = 1, every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost), and the serial input `din` enters at bit 5. With `en` = 0 nothing changes. `rst` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 0.

Worked example: After a reset `q` = 6'b000000; three edges with `en` = 1 and `din` = 1, 1, 0 give `q` = 6'b100000, 6'b110000, 6'b011000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
