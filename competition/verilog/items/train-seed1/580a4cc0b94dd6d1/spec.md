Write a synthesizable Verilog module named `block_016611`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [3:0]  q

Behaviour: a 4-bit linear-feedback shift register whose state is the output `q`. All changes happen on the rising edge of `clk`. `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 4'd2. Otherwise, when `en` is 1 the register advances one step, and when `en` is 0 it holds its value. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 3; in addition, when that outgoing bit (the old bit 0) is 1, bits 0 of the shifted value are inverted. Equivalently, next = shifted ^ (4'b0001 if the old bit 0 is 1, else 0).

Example: After a reset `q` = 4'b0010; three advancing edges then give 4'b0001, 4'b1001, 4'b1101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
