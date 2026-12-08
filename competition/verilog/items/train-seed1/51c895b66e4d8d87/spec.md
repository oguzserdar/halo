Write a synthesizable Verilog module named `path_12a48e`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [4:0]  value

Behaviour: a 5-bit linear-feedback shift register whose state is the output `value`. All changes happen on the rising edge of `clk`. `clr_n` is a synchronous reset, active low: on an edge where it is active, `value` becomes 5'd30. Otherwise, when `ce` is 1 the register advances one step, and when `ce` is 0 it holds its value. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 4; in addition, when that outgoing bit (the old bit 0) is 1, bits 1 of the shifted value are inverted. Equivalently, next = shifted ^ (5'b00010 if the old bit 0 is 1, else 0).

Example: After a reset `value` = 5'b11110; three advancing edges then give 5'b01111, 5'b10101, 5'b11000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
