Write a synthesizable Verilog module named `cell_ad80ab`.

Ports:
- input        clk
- input         reset
- input         enable
- output [8:0]  state

Behaviour: a 9-bit linear-feedback shift register whose state is the output `state`. All changes happen on the rising edge of `clk`. `reset` is a synchronous reset, active high: on an edge where it is active, `state` becomes 9'd282. Otherwise, when `enable` is 1 the register advances one step, and when `enable` is 0 it holds its value. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 8 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 8) is 1, bits 1, 4 and 6 of the shifted value are inverted. Equivalently, next = shifted ^ (9'b001010010 if the old bit 8 is 1, else 0).

Example: After a reset `state` = 9'b100011010; three advancing edges then give 9'b001100111, 9'b011001110, 9'b110011100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
