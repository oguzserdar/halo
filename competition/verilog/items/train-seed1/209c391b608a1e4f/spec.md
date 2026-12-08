Write a synthesizable Verilog module named `unit_ada6f4`.

Ports:
- input        clk
- input         rst_n
- input         en
- input         load
- input  [8:0]  din
- output [8:0]  q

Sequential circuit (rising edge of `clk`, all controls synchronous). `q` is a 9-bit register used as a linear-feedback shift register. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 8 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 8) is 1, bits 3 of the shifted value are inverted. Equivalently, next = shifted ^ (9'b000001000 if the old bit 8 is 1, else 0). `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 9'd342. Else, when `load` is 1, `q` is loaded with `din` (regardless of `en`). When `en` is 0 (and no reset or load is active), `q` keeps its value.

After a reset `q` = 9'b101010110; three advancing edges then give 9'b010100101, 9'b101001010, 9'b010011101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
