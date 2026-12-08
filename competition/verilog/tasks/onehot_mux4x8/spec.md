Write a synthesizable Verilog module named `onehot_mux4x8`.

Ports:
- input  [3:0] sel
- input  [7:0] d0
- input  [7:0] d1
- input  [7:0] d2
- input  [7:0] d3
- output [7:0] y

Behaviour (purely combinational):
- `sel` is meant to be one-hot. When sel = 4'b0001, y = d0; 4'b0010 gives d1; 4'b0100 gives d2; 4'b1000 gives d3.
- When `sel` is not exactly one-hot (zero bits set, or two or more bits set), y must be 8'h00.
