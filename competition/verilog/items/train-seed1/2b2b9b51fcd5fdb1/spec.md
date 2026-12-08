Write a synthesizable Verilog module named `cell_bb5ec8`.

Ports:
- input        clk
- input         rst
- input         en
- output [5:0]  q

Behaviour: a 6-bit linear-feedback shift register whose state is the output `q`. All changes happen on the rising edge of `clk`. `rst` is a synchronous reset, active high: on an edge where it is active, `q` becomes 6'd32. Otherwise, when `en` is 1 the register advances one step, and when `en` is 0 it holds its value. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 5 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 5) is 1, bits 1, 3 and 5 of the shifted value are inverted. Equivalently, next = shifted ^ (6'b101010 if the old bit 5 is 1, else 0).

Example: After a reset `q` = 6'b100000; three advancing edges then give 6'b101011, 6'b111101, 6'b010001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
