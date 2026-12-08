Write a synthesizable Verilog module named `stage_9b8879`.

Ports:
- input        clk
- input         srst_n
- input         step
- output [5:0]  out

Implement an LFSR of 6 bits, registered on the rising edge of `clk`, with the current state driven on `out`. Priority on each edge: reset, then advance (`step`). `srst_n` is a synchronous reset, active low: on an edge where it is active, `out` becomes 6'd57. An advance happens only on edges where `step` is 1.

Step rule. Galois form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 5 leaves and re-enters at bit 0; in addition, when that outgoing bit (the old bit 5) is 1, bits 3 of the shifted value are inverted. Equivalently, next = shifted ^ (6'b001000 if the old bit 5 is 1, else 0).

Worked example: After a reset `out` = 6'b111001; three advancing edges then give 6'b111011, 6'b111111, 6'b110111.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
