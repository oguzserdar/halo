Write a synthesizable Verilog module named `cell_b03295`.

Ports:
- input        clk
- input         reset
- input         ld
- input         shift
- input  [3:0]  data
- output        ser_out

Behaviour: a 4-bit parallel-load, serial-out shift register, updated on the rising edge of `clk`. `reset` is a synchronous reset, active high: on a rising edge where it is active the register becomes 0 (so `ser_out` becomes 0). Else, when `ld` is 1 the register is loaded with `data` (whatever `shift` is). Else, when `shift` is 1 the register shifts right: every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost), and bit 3 becomes 0. Otherwise it holds. The serial output `ser_out` is always the register's bit 0.

Example: An edge with `ld` = 1 and `data` = 4'b1111 makes `ser_out` = 1; the next 4 edges with `ld` = 0 and `shift` = 1 make `ser_out` = 1, 1, 1, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
