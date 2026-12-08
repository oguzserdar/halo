Write a synthesizable Verilog module named `block_d204df`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [3:0]  value

Behaviour: a 4-bit linear-feedback shift register whose state is the output `value`. All changes happen on the rising edge of `clk`. `clr_n` is a synchronous reset, active low: on an edge where it is active, `value` becomes 4'd2. Otherwise, when `ce` is 1 the register advances one step, and when `ce` is 0 it holds its value. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 3 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 3) is 1, bits 2 of the shifted value are inverted. Equivalently, next = shifted ^ (4'b0100 if the old bit 3 is 1, else 0).

Example: After a reset `value` = 4'b0010; three advancing edges then give 4'b0100, 4'b1000, 4'b0101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
