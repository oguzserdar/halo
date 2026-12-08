Write a synthesizable Verilog module named `cell_bb73d0`.

Ports:
- input        clk
- input         srst
- input         step
- input         set
- input  [9:0]  init
- output [9:0]  out

Implement an LFSR of 10 bits, registered on the rising edge of `clk`, with the current state driven on `out`. Priority on each edge: reset, then load (`set`), then advance (`step`). `srst` is a synchronous reset, active high: on an edge where it is active, `out` becomes 10'd735. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). An advance happens only on edges where `step` is 1.

Step rule. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 9 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 2 and 8 of `out`.

Worked example: After a reset `out` = 10'b1011011111; three advancing edges then give 10'b0101101111, 10'b1010110111, 10'b0101011011.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
