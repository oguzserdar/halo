Write a synthesizable Verilog module named `path_bd5f42`.

Ports:
- input        clk
- input         rst
- input         en
- output [4:0]  q

Behaviour: a 5-bit linear-feedback shift register whose state is the output `q`. All changes happen on the rising edge of `clk`. `rst` is a synchronous reset, active high: on an edge where it is active, `q` becomes 5'd18. Otherwise, when `en` is 1 the register advances one step, and when `en` is 0 it holds its value. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 4 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 4) is 1, bits 1 of the shifted value are inverted. Equivalently, next = shifted ^ (5'b00010 if the old bit 4 is 1, else 0).

Example: After a reset `q` = 5'b10010; three advancing edges then give 5'b00111, 5'b01110, 5'b11100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
