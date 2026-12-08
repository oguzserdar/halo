Write a synthesizable Verilog module named `engine_cd7cd2`.

Ports:
- input        clk
- input         srst
- input         step
- output [5:0]  out

Behaviour: a 6-bit linear-feedback shift register whose state is the output `out`. All changes happen on the rising edge of `clk`. `srst` is a synchronous reset, active high: on an edge where it is active, `out` becomes 6'd15. Otherwise, when `step` is 1 the register advances one step, and when `step` is 0 it holds its value. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 5; in addition, when that outgoing bit (the old bit 0) is 1, bits 0 and 2 of the shifted value are inverted. Equivalently, next = shifted ^ (6'b000101 if the old bit 0 is 1, else 0).

Example: After a reset `out` = 6'b001111; three advancing edges then give 6'b100010, 6'b010001, 6'b101101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
