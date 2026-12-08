Write a synthesizable Verilog module named `path_0a84af`.

Ports:
- input        clk
- input         rst
- input         en
- input         load
- input  [8:0]  din
- output [8:0]  q

Sequential circuit (rising edge of `clk`, all controls synchronous). `q` is a 9-bit register used as a linear-feedback shift register. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 8 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 8) is 1, bits 6 of the shifted value are inverted. Equivalently, next = shifted ^ (9'b001000000 if the old bit 8 is 1, else 0). `rst` is a synchronous reset, active high: on an edge where it is active, `q` becomes 9'd23. Else, when `load` is 1, `q` is loaded with `din` (regardless of `en`). When `en` is 0 (and no reset or load is active), `q` keeps its value.

After a reset `q` = 9'b000010111; three advancing edges then give 9'b000101110, 9'b001011100, 9'b010111000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
