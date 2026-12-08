Write a synthesizable Verilog module named `logic_605a58`.

Ports:
- input        clk
- input         clr
- input         ce
- input         wr
- input  [4:0]  d
- output [4:0]  value

Implement an LFSR of 5 bits, registered on the rising edge of `clk`, with the current state driven on `value`. Priority on each edge: reset, then load (`wr`), then advance (`ce`). `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 5'd22. Else, when `wr` is 1, `value` is loaded with `d` (regardless of `ce`). An advance happens only on edges where `ce` is 1.

Step rule. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 4; in addition, when that outgoing bit (the old bit 0) is 1, bits 2 of the shifted value are inverted. Equivalently, next = shifted ^ (5'b00100 if the old bit 0 is 1, else 0).

Worked example: After a reset `value` = 5'b10110; three advancing edges then give 5'b01011, 5'b10001, 5'b11100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
