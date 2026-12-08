Write a synthesizable Verilog module named `block_039852`.

Ports:
- input        clk
- input         rst_n
- input         en
- input         load
- input  [4:0]  din
- output [4:0]  q

Behaviour: a 5-bit linear-feedback shift register whose state is the output `q`. All changes happen on the rising edge of `clk`. `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 5'd17. Else, when `load` is 1, `q` is loaded with `din` (regardless of `en`). Otherwise, when `en` is 1 the register advances one step, and when `en` is 0 it holds its value. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 4 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 4) is 1, bits 4 of the shifted value are inverted. Equivalently, next = shifted ^ (5'b10000 if the old bit 4 is 1, else 0).

Example: After a reset `q` = 5'b10001; three advancing edges then give 5'b10011, 5'b10111, 5'b11111.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
