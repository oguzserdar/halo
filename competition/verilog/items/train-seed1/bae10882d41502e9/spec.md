Write a synthesizable Verilog module named `unit_ad2b51`.

Ports:
- input        clk
- input         srst
- input         step
- output [7:0]  out

Implement an LFSR of 8 bits, registered on the rising edge of `clk`, with the current state driven on `out`. Priority on each edge: reset, then advance (`step`). `srst` is a synchronous reset, active high: on an edge where it is active, `out` becomes 8'd178. An advance happens only on edges where `step` is 1.

Step rule. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 7 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 5, 6 and 7 of `out`.

Worked example: After a reset `out` = 8'b10110010; three advancing edges then give 8'b01100100, 8'b11001000, 8'b10010000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
