Write a synthesizable Verilog module named `logic_af80d0`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [6:0]  value

Behaviour: a 7-bit linear-feedback shift register whose state is the output `value`. All changes happen on the rising edge of `clk`. `clr_n` is a synchronous reset, active low: on an edge where it is active, `value` becomes 7'd1. Otherwise, when `ce` is 1 the register advances one step, and when `ce` is 0 it holds its value. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 6 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 6) is 1, bits 6 of the shifted value are inverted. Equivalently, next = shifted ^ (7'b1000000 if the old bit 6 is 1, else 0).

Example: After a reset `value` = 7'b0000001; three advancing edges then give 7'b0000010, 7'b0000100, 7'b0001000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
