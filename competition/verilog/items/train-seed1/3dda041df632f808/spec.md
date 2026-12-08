Write a synthesizable Verilog module named `unit_62b9a3`.

Ports:
- input        clk
- input         rst_n
- input         load
- input         en
- input  [6:0]  d
- output        sout

Sequential circuit, rising edge of `clk`, synchronous controls. A 7-bit internal register is loaded from `d` when `load` is 1 and otherwise, when `en` is 1, shifted right (every bit moves one place towards the LSB (bit i takes the old bit i+1, the old bit 0 is lost); a 0 enters at bit 6); a load takes precedence over a shift, and with neither the register holds. `sout` = register bit 0. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the register becomes 0 (so `sout` becomes 0).

An edge with `load` = 1 and `d` = 7'b0001001 makes `sout` = 1; the next 7 edges with `load` = 0 and `en` = 1 make `sout` = 0, 0, 1, 0, 0, 0, 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
