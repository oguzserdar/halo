Write a synthesizable Verilog module named `cell_2f5f30`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [8:0]  q

Behaviour: a 9-bit linear-feedback shift register whose state is the output `q`. All changes happen on the rising edge of `clk`. `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 9'd323. Otherwise, when `en` is 1 the register advances one step, and when `en` is 0 it holds its value. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 8; in addition, when that outgoing bit (the old bit 0) is 1, bits 0, 2 and 5 of the shifted value are inverted. Equivalently, next = shifted ^ (9'b000100101 if the old bit 0 is 1, else 0).

Example: After a reset `q` = 9'b101000011; three advancing edges then give 9'b110000100, 9'b011000010, 9'b001100001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
