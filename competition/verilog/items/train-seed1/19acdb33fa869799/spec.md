Write a synthesizable Verilog module named `stage_a5302c`.

Ports:
- input        clk
- input         srst
- input         capture
- input         step
- input  [3:0]  word
- output        bit_out

Behaviour: a 4-bit parallel-load, serial-out shift register, updated on the rising edge of `clk`. `srst` is a synchronous reset, active high: on a rising edge where it is active the register becomes 0 (so `bit_out` becomes 0). Else, when `capture` is 1 the register is loaded with `word` (whatever `step` is). Else, when `step` is 1 the register shifts left: every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 3 is lost), and bit 0 becomes 0. Otherwise it holds. The serial output `bit_out` is always the register's bit 3.

Example: An edge with `capture` = 1 and `word` = 4'b1110 makes `bit_out` = 1; the next 4 edges with `capture` = 0 and `step` = 1 make `bit_out` = 1, 1, 0, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
