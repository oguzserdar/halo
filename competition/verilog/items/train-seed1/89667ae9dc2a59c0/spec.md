Write a synthesizable Verilog module named `block_fecfe1`.

Ports:
- input        clk
- input         reset_n
- input         shift
- input         sin
- output [6:0]  data

Sequential circuit (rising edge of `clk`, synchronous controls). `data` is a 7-bit register fed serially from `sin` at bit 6: when `shift` is 1, every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost). `reset_n` is a synchronous reset, active low: on a rising edge where it is active, `data` becomes 0.

After a reset `data` = 7'b0000000; three edges with `shift` = 1 and `sin` = 1, 1, 1 give `data` = 7'b1000000, 7'b1100000, 7'b1110000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
