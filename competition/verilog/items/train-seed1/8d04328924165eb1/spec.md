Write a synthesizable Verilog module named `unit_fa336f`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [8:0]  value

Implement an LFSR of 9 bits, registered on the rising edge of `clk`, with the current state driven on `value`. Priority on each edge: reset, then advance (`ce`). `clr_n` is a synchronous reset, active low: on an edge where it is active, `value` becomes 9'd129. An advance happens only on edges where `ce` is 1.

Step rule. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 8 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 2, 6 and 8 of `value`.

Worked example: After a reset `value` = 9'b010000001; three advancing edges then give 9'b100000011, 9'b000000110, 9'b000001101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
