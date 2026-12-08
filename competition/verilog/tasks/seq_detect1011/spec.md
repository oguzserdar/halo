Write a synthesizable Verilog module named `seq_detect1011`, an overlapping detector for the serial pattern 1, 0, 1, 1.

Ports:
- input  clk
- input  rst
- input  x
- output hit

Behaviour (all registers update on the rising edge of `clk`):
- The module samples `x` at every rising edge and keeps the previous three samples h[2:0] (h[0] the most recent).
- At each rising edge with rst = 0: hit <= ({h[2:0], x} == 4'b1011), then h <= {h[1:0], x}. So `hit` is a registered one-cycle pulse after the edge that sampled the final 1 of the pattern, with the oldest sample first.
- Matches may overlap: the input stream 1,0,1,1,0,1,1 produces two hits.
- `rst` (synchronous, active high): h <= 3'b000 and hit <= 0.
