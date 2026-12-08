Write a synthesizable Verilog module named `engine_032898`.

Ports:
- input        clk
- input         reset_n
- input         enable
- output [7:0]  state

Implement an LFSR of 8 bits, registered on the rising edge of `clk`, with the current state driven on `state`. Priority on each edge: reset, then advance (`enable`). `reset_n` is a synchronous reset, active low: on an edge where it is active, `state` becomes 8'd115. An advance happens only on edges where `enable` is 1.

Step rule. Galois form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves and re-enters at bit 7; in addition, when that outgoing bit (the old bit 0) is 1, bits 2, 3 and 6 of the shifted value are inverted. Equivalently, next = shifted ^ (8'b01001100 if the old bit 0 is 1, else 0).

Worked example: After a reset `state` = 8'b01110011; three advancing edges then give 8'b11110101, 8'b10110110, 8'b01011011.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
