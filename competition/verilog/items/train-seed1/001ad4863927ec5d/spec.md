Write a synthesizable Verilog module named `block_b5fbbe`.

Ports:
- input        clk
- input         reset
- input         enable
- output [5:0]  state

Implement an LFSR of 6 bits, registered on the rising edge of `clk`, with the current state driven on `state`. Priority on each edge: reset, then advance (`enable`). `reset` is a synchronous reset, active high: on an edge where it is active, `state` becomes 6'd61. An advance happens only on edges where `enable` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 5 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 5) is 1, bits 1, 3 and 5 of the shifted value are inverted. Equivalently, next = shifted ^ (6'b101010 if the old bit 5 is 1, else 0).

Worked example: After a reset `state` = 6'b111101; three advancing edges then give 6'b010001, 6'b100010, 6'b101111.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
