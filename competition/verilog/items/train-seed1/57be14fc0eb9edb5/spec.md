Write a synthesizable Verilog module named `core_d304b2`.

Ports:
- input        clk
- input         clr_n
- input         wr
- input         ce
- input  [5:0]  par_in
- output        q

Behaviour: a 6-bit parallel-load, serial-out shift register, updated on the rising edge of `clk`. `clr_n` is a synchronous reset, active low: on a rising edge where it is active the register becomes 0 (so `q` becomes 0). Else, when `wr` is 1 the register is loaded with `par_in` (whatever `ce` is). Else, when `ce` is 1 the register shifts left: every bit moves one place towards the MSB (bit i takes the old bit i-1, the old bit 5 is lost), and bit 0 becomes 0. Otherwise it holds. The serial output `q` is always the register's bit 5.

Example: An edge with `wr` = 1 and `par_in` = 6'b111000 makes `q` = 1; the next 6 edges with `wr` = 0 and `ce` = 1 make `q` = 1, 1, 0, 0, 0, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
