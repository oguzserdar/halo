Write a synthesizable Verilog module named `block_c449e6`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [7:0]  value

Sequential circuit (rising edge of `clk`, all controls synchronous). `value` is a 8-bit register used as a linear-feedback shift register. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 7 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 7) is 1, bits 1 of the shifted value are inverted. Equivalently, next = shifted ^ (8'b00000010 if the old bit 7 is 1, else 0). `clr_n` is a synchronous reset, active low: on an edge where it is active, `value` becomes 8'd144. When `ce` is 0 (and no reset is active), `value` keeps its value.

After a reset `value` = 8'b10010000; three advancing edges then give 8'b00100011, 8'b01000110, 8'b10001100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
