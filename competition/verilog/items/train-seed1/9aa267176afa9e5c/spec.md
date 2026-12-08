Write a synthesizable Verilog module named `cell_78b276`.

Ports:
- input        clk
- input         clr
- input         ce
- output [5:0]  value

Implement an LFSR of 6 bits, registered on the rising edge of `clk`, with the current state driven on `value`. Priority on each edge: reset, then advance (`ce`). `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 6'd51. An advance happens only on edges where `ce` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 5 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 5) is 1, bits 1 and 4 of the shifted value are inverted. Equivalently, next = shifted ^ (6'b010010 if the old bit 5 is 1, else 0).

Worked example: After a reset `value` = 6'b110011; three advancing edges then give 6'b110101, 6'b111001, 6'b100001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
