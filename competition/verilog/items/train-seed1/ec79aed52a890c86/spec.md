Write a synthesizable Verilog module named `block_9965bc`.

Ports:
- input        clk
- input         clr
- input         ce
- input         wr
- input  [6:0]  d
- output [6:0]  value

Implement an LFSR of 7 bits, registered on the rising edge of `clk`, with the current state driven on `value`. Priority on each edge: reset, then load (`wr`), then advance (`ce`). `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 7'd121. Else, when `wr` is 1, `value` is loaded with `d` (regardless of `ce`). An advance happens only on edges where `ce` is 1.

Step rule. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 6 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 1, 4 and 6 of `value`.

Worked example: After a reset `value` = 7'b1111001; three advancing edges then give 7'b1110011, 7'b1100110, 7'b1001100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
