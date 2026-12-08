Write a synthesizable Verilog module named `engine_596db9`.

Ports:
- input        clk
- input         srst
- input         step
- output [3:0]  out

Implement an LFSR of 4 bits, registered on the rising edge of `clk`, with the current state driven on `out`. Priority on each edge: reset, then advance (`step`). `srst` is a synchronous reset, active high: on an edge where it is active, `out` becomes 4'd4. An advance happens only on edges where `step` is 1.

Step rule. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 3 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 1 and 3 of `out`.

Worked example: After a reset `out` = 4'b0100; three advancing edges then give 4'b1000, 4'b0001, 4'b0010.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
