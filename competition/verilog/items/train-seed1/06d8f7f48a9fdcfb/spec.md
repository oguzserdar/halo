Write a synthesizable Verilog module named `unit_243764`.

Ports:
- input        clk
- input         clr
- input         ce
- input         wr
- input  [5:0]  d
- output [5:0]  value

Sequential circuit (rising edge of `clk`, all controls synchronous). `value` is a 6-bit register used as a linear-feedback shift register. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 5; in addition, when that outgoing bit (the old bit 0) is 1, bits 1 of the shifted value are inverted. Equivalently, next = shifted ^ (6'b000010 if the old bit 0 is 1, else 0). `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 6'd46. Else, when `wr` is 1, `value` is loaded with `d` (regardless of `ce`). When `ce` is 0 (and no reset or load is active), `value` keeps its value.

After a reset `value` = 6'b101110; three advancing edges then give 6'b010111, 6'b101001, 6'b110110.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
