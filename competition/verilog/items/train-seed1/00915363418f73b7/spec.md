Write a synthesizable Verilog module named `core_20eff5`.

Ports:
- input  [3:0]  sel
- input         enable_n
- output [15:0] out

Behaviour (purely combinational): when `enable_n` is 0, exactly one bit of `out` is 1, the bit whose position equals the unsigned value of `sel` (bit 0 for sel = 0, bit 15 for sel = 15); when `enable_n` is 1, `out` is all zeros. Example: enable_n = 0, sel = 9 gives out = 16'b0000001000000000.
