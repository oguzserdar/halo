Write a synthesizable Verilog module named `cell_d4ca77`.

Ports:
- input        clk
- input         srst_n
- input         step
- input         set
- input  [5:0]  init
- output [5:0]  out

Sequential circuit (rising edge of `clk`, all controls synchronous). `out` is a 6-bit register used as a linear-feedback shift register. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 5; in addition, when that outgoing bit (the old bit 0) is 1, bits 1 and 2 of the shifted value are inverted. Equivalently, next = shifted ^ (6'b000110 if the old bit 0 is 1, else 0). `srst_n` is a synchronous reset, active low: on an edge where it is active, `out` becomes 6'd43. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). When `step` is 0 (and no reset or load is active), `out` keeps its value.

After a reset `out` = 6'b101011; three advancing edges then give 6'b110011, 6'b111111, 6'b111001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
