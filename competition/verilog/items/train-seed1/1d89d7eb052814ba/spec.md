Write a synthesizable Verilog module named `cell_58d0fb`.

Ports:
- input        clk
- input         srst_n
- input         step
- input         set
- input  [4:0]  init
- output [4:0]  out

Implement an LFSR of 5 bits, registered on the rising edge of `clk`, with the current state driven on `out`. Priority on each edge: reset, then load (`set`), then advance (`step`). `srst_n` is a synchronous reset, active low: on an edge where it is active, `out` becomes 5'd16. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). An advance happens only on edges where `step` is 1.

Step rule. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 4 receives the feedback bit, the XOR of the current (pre-shift) bits 0 and 1 of `out`.

Worked example: After a reset `out` = 5'b10000; three advancing edges then give 5'b01000, 5'b00100, 5'b00010.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
