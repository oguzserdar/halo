Write a synthesizable Verilog module named `cell_22abf0`.

Ports:
- input        clk
- input         reset_n
- input         enable
- input         ld
- input  [5:0]  data
- output [5:0]  state

Sequential circuit (rising edge of `clk`, all controls synchronous). `state` is a 6-bit register used as a linear-feedback shift register. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 5; in addition, when that outgoing bit (the old bit 0) is 1, bits 1 of the shifted value are inverted. Equivalently, next = shifted ^ (6'b000010 if the old bit 0 is 1, else 0). `reset_n` is a synchronous reset, active low: on an edge where it is active, `state` becomes 6'd55. Else, when `ld` is 1, `state` is loaded with `data` (regardless of `enable`). When `enable` is 0 (and no reset or load is active), `state` keeps its value.

After a reset `state` = 6'b110111; three advancing edges then give 6'b111001, 6'b111110, 6'b011111.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
