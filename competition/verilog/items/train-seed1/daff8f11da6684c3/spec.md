Write a synthesizable Verilog module named `cell_5a2808`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [5:0]  q

Behaviour: a 6-bit linear-feedback shift register whose state is the output `q`. All changes happen on the rising edge of `clk`. `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 6'd46. Otherwise, when `en` is 1 the register advances one step, and when `en` is 0 it holds its value. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 5; in addition, when that outgoing bit (the old bit 0) is 1, bits 0, 1 and 4 of the shifted value are inverted. Equivalently, next = shifted ^ (6'b010011 if the old bit 0 is 1, else 0).

Example: After a reset `q` = 6'b101110; three advancing edges then give 6'b010111, 6'b111000, 6'b011100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
