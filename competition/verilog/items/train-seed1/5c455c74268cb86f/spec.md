Write a synthesizable Verilog module named `logic_a86541`.

Ports:
- input        clk
- input         reset_n
- input         shift
- input         sin
- output [5:0]  data

Sequential circuit (rising edge of `clk`, synchronous controls). `data` is a 6-bit register fed serially from `sin` at bit 0: when `shift` is 1, every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 5 is lost). `reset_n` is a synchronous reset, active low: on a rising edge where it is active, `data` becomes 0.

After a reset `data` = 6'b000000; three edges with `shift` = 1 and `sin` = 1, 0, 0 give `data` = 6'b000001, 6'b000010, 6'b000100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
