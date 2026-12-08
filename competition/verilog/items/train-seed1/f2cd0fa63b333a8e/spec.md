Write a synthesizable Verilog module named `logic_e63354`.

Ports:
- input        clk
- input         clr
- input         wr
- input         ce
- input  [4:0]  par_in
- output        q

Sequential circuit, rising edge of `clk`, synchronous controls. A 5-bit internal register is loaded from `par_in` when `wr` is 1 and otherwise, when `ce` is 1, shifted right (every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost); a 0 enters at bit 4); a load takes precedence over a shift, and with neither the register holds. `q` = register bit 0. `clr` is a synchronous reset, active high: on a rising edge where it is active the register becomes 0 (so `q` becomes 0).

An edge with `wr` = 1 and `par_in` = 5'b10111 makes `q` = 1; the next 5 edges with `wr` = 0 and `ce` = 1 make `q` = 1, 1, 0, 1, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
