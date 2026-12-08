Write a synthesizable Verilog module named `logic_1c7f0e`.

Ports:
- input        clk
- input         srst
- input         step
- input         set
- input  [8:0]  init
- output [8:0]  out

Sequential circuit (rising edge of `clk`, all controls synchronous). `out` is a 9-bit register used as a linear-feedback shift register. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 8; in addition, when that outgoing bit (the old bit 0) is 1, bits 1, 2 and 5 of the shifted value are inverted. Equivalently, next = shifted ^ (9'b000100110 if the old bit 0 is 1, else 0). `srst` is a synchronous reset, active high: on an edge where it is active, `out` becomes 9'd230. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). When `step` is 0 (and no reset or load is active), `out` keeps its value.

After a reset `out` = 9'b011100110; three advancing edges then give 9'b001110011, 9'b100011111, 9'b110101001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
