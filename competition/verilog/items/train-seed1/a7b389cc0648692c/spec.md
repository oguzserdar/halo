Write a synthesizable Verilog module named `core_7ffea6`.

Ports:
- input        clk
- input         rst
- input         en
- input         din
- output [7:0]  q

Behaviour: a 8-bit serial-in, parallel-out shift register; its contents are the output `q`. `rst` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 0. Otherwise, on a rising edge of `clk` where `en` is 1, every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost) and bit 7 takes `din`; when `en` is 0 the register holds.

Example: After a reset `q` = 8'b00000000; three edges with `en` = 1 and `din` = 1, 0, 0 give `q` = 8'b10000000, 8'b01000000, 8'b00100000.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
