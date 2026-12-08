Write a synthesizable Verilog module named `unit_b9a82e`.

Ports:
- input        clk
- input         clr
- input         ce
- input         wr
- input  [7:0]  d
- output [7:0]  value

Implement an LFSR of 8 bits, registered on the rising edge of `clk`, with the current state driven on `value`. Priority on each edge: reset, then load (`wr`), then advance (`ce`). `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 8'd199. Else, when `wr` is 1, `value` is loaded with `d` (regardless of `ce`). An advance happens only on edges where `ce` is 1.

Step rule. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 7 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 1 and 5 of `value`.

Worked example: After a reset `value` = 8'b11000111; three advancing edges then give 8'b01100011, 8'b10110001, 8'b01011000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
