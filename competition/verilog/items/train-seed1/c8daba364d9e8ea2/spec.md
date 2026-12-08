Write a synthesizable Verilog module named `unit_c60143`.

Ports:
- input        clk
- input         srst_n
- input         capture
- input         step
- input  [4:0]  word
- output        bit_out

Behaviour: a 5-bit parallel-load, serial-out shift register, updated on the rising edge of `clk`. `srst_n` is a synchronous reset, active low: on a rising edge where it is active the register becomes 0 (so `bit_out` becomes 0). Else, when `capture` is 1 the register is loaded with `word` (whatever `step` is). Else, when `step` is 1 the register shifts left: every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 4 is lost), and bit 0 becomes 0. Otherwise it holds. The serial output `bit_out` is always the register's bit 4.

Example: An edge with `capture` = 1 and `word` = 5'b10111 makes `bit_out` = 1; the next 5 edges with `capture` = 0 and `step` = 1 make `bit_out` = 0, 1, 1, 1, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
