Write a synthesizable Verilog module named `path_99d819`.

Ports:
- input        clk
- input         clr
- input         ce
- input         wr
- input  [6:0]  d
- output [6:0]  value

Sequential circuit (rising edge of `clk`, all controls synchronous). `value` is a 7-bit register used as a linear-feedback shift register. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 6; in addition, when that outgoing bit (the old bit 0) is 1, bits 3 and 5 of the shifted value are inverted. Equivalently, next = shifted ^ (7'b0101000 if the old bit 0 is 1, else 0). `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 7'd13. Else, when `wr` is 1, `value` is loaded with `d` (regardless of `ce`). When `ce` is 0 (and no reset or load is active), `value` keeps its value.

After a reset `value` = 7'b0001101; three advancing edges then give 7'b1101110, 7'b0110111, 7'b1110011.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
