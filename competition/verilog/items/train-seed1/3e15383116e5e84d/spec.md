Write a synthesizable Verilog module named `core_cbdfa5`.

Ports:
- input        clk
- input         reset_n
- input         enable
- output [4:0]  state

Sequential circuit (rising edge of `clk`, all controls synchronous). `state` is a 5-bit register used as a linear-feedback shift register. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 4; in addition, when that outgoing bit (the old bit 0) is 1, bits 0, 1 and 2 of the shifted value are inverted. Equivalently, next = shifted ^ (5'b00111 if the old bit 0 is 1, else 0). `reset_n` is a synchronous reset, active low: on an edge where it is active, `state` becomes 5'd20. When `enable` is 0 (and no reset is active), `state` keeps its value.

After a reset `state` = 5'b10100; three advancing edges then give 5'b01010, 5'b00101, 5'b10101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
