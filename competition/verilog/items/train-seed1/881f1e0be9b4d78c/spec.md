Write a synthesizable Verilog module named `unit_abf7f8`.

Ports:
- input        clk
- input         clr
- input         ce
- output [4:0]  value

Implement an LFSR of 5 bits, registered on the rising edge of `clk`, with the current state driven on `value`. Priority on each edge: reset, then advance (`ce`). `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 5'd26. An advance happens only on edges where `ce` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 4 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 4) is 1, bits 3 of the shifted value are inverted. Equivalently, next = shifted ^ (5'b01000 if the old bit 4 is 1, else 0).

Worked example: After a reset `value` = 5'b11010; three advancing edges then give 5'b11101, 5'b10011, 5'b01111.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
