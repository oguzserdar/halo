Write a synthesizable Verilog module named `logic_2d5124`.

Ports:
- input        clk
- input         rst
- input         en
- input         load
- input  [7:0]  din
- output [7:0]  q

Behaviour: a 8-bit linear-feedback shift register whose state is the output `q`. All changes happen on the rising edge of `clk`. `rst` is a synchronous reset, active high: on an edge where it is active, `q` becomes 8'd224. Else, when `load` is 1, `q` is loaded with `din` (regardless of `en`). Otherwise, when `en` is 1 the register advances one step, and when `en` is 0 it holds its value. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 7; in addition, when that outgoing bit (the old bit 0) is 1, bits 4 and 6 of the shifted value are inverted. Equivalently, next = shifted ^ (8'b01010000 if the old bit 0 is 1, else 0).

Example: After a reset `q` = 8'b11100000; three advancing edges then give 8'b01110000, 8'b00111000, 8'b00011100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
