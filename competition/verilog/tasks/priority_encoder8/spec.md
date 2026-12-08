Write a synthesizable Verilog module named `priority_encoder8`.

Ports:
- input  [7:0] req
- output [2:0] idx
- output       valid

Behaviour (purely combinational):
- `valid` is 1 when any bit of `req` is 1, otherwise 0.
- `idx` is the index of the highest-numbered bit of `req` that is 1. For example, req = 8'b0010_0110 gives idx = 5.
- When `req` is 0, `idx` must be 0.
