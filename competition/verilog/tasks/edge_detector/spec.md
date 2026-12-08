Write a synthesizable Verilog module named `edge_detector`.

Ports:
- input  clk
- input  rst
- input  d
- output rise
- output fall

Behaviour (all registers update on the rising edge of `clk`):
- The module keeps `prev`, the value of `d` it sampled at the previous rising edge.
- At each rising edge with rst = 0: rise <= d & ~prev, fall <= ~d & prev, and prev <= d. So `rise` (or `fall`) is a registered one-cycle pulse that follows the edge at which `d` was first sampled high (or low).
- `rst` is synchronous and active high: prev, rise and fall all become 0.
- `rise` and `fall` must be register outputs, not combinational functions of `d`.
