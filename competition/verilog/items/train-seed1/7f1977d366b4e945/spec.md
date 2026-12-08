Write a synthesizable Verilog module named `stage_3b5e5a`.

Ports:
- input        clk
- input         reset_n
- input         enable
- output [7:0]  state

Sequential circuit (rising edge of `clk`, all controls synchronous). `state` is a 8-bit register used as a linear-feedback shift register. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 7 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 7) is 1, bits 5 and 7 of the shifted value are inverted. Equivalently, next = shifted ^ (8'b10100000 if the old bit 7 is 1, else 0). `reset_n` is a synchronous reset, active low: on an edge where it is active, `state` becomes 8'd151. When `enable` is 0 (and no reset is active), `state` keeps its value.

After a reset `state` = 8'b10010111; three advancing edges then give 8'b10001111, 8'b10111111, 8'b11011111.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
