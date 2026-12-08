Write a synthesizable Verilog module named `core_923cd6`.

Ports:
- input        clk
- input         reset
- input         enable
- output [8:0]  state

Sequential circuit (rising edge of `clk`, all controls synchronous). `state` is a 9-bit register used as a linear-feedback shift register. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 8 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 8) is 1, bits 1 of the shifted value are inverted. Equivalently, next = shifted ^ (9'b000000010 if the old bit 8 is 1, else 0). `reset` is a synchronous reset, active high: on an edge where it is active, `state` becomes 9'd202. When `enable` is 0 (and no reset is active), `state` keeps its value.

After a reset `state` = 9'b011001010; three advancing edges then give 9'b110010100, 9'b100101011, 9'b001010101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
