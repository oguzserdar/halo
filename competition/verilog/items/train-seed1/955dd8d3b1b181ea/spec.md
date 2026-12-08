Write a synthesizable Verilog module named `logic_6276c0`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [4:0]  value

Sequential circuit (rising edge of `clk`, all controls synchronous). `value` is a 5-bit register used as a linear-feedback shift register. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 4 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 4) is 1, bits 1, 2 and 3 of the shifted value are inverted. Equivalently, next = shifted ^ (5'b01110 if the old bit 4 is 1, else 0). `clr_n` is a synchronous reset, active low: on an edge where it is active, `value` becomes 5'd27. When `ce` is 0 (and no reset is active), `value` keeps its value.

After a reset `value` = 5'b11011; three advancing edges then give 5'b11001, 5'b11101, 5'b10101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
