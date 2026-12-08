Write a synthesizable Verilog module named `core_279792`.

Ports:
- input        clk
- input         rst_n
- input         en
- input         load
- input  [3:0]  din
- output [3:0]  q

Sequential circuit (rising edge of `clk`, all controls synchronous). `q` is a 4-bit register used as a linear-feedback shift register. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 3; in addition, when that outgoing bit (the old bit 0) is 1, bits 0 and 2 of the shifted value are inverted. Equivalently, next = shifted ^ (4'b0101 if the old bit 0 is 1, else 0). `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 4'd12. Else, when `load` is 1, `q` is loaded with `din` (regardless of `en`). When `en` is 0 (and no reset or load is active), `q` keeps its value.

After a reset `q` = 4'b1100; three advancing edges then give 4'b0110, 4'b0011, 4'b1100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
