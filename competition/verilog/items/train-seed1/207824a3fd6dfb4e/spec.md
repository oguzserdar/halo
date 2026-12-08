Write a synthesizable Verilog module named `path_9a1d28`.

Ports:
- input        clk
- input         clr
- input         ce
- output [3:0]  value

Implement an LFSR of 4 bits, registered on the rising edge of `clk`, with the current state driven on `value`. Priority on each edge: reset, then advance (`ce`). `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 4'd2. An advance happens only on edges where `ce` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 3 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 3) is 1, bits 2 of the shifted value are inverted. Equivalently, next = shifted ^ (4'b0100 if the old bit 3 is 1, else 0).

Worked example: After a reset `value` = 4'b0010; three advancing edges then give 4'b0100, 4'b1000, 4'b0101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
