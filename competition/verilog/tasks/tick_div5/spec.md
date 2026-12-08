Write a synthesizable Verilog module named `tick_div5`, an enable-gated divide-by-5 tick generator.

Ports:
- input        clk
- input        rst
- input        en
- output [2:0] phase
- output       tick

Behaviour (all registers update on the rising edge of `clk`):
- `rst` (synchronous, active high): phase <= 0, tick <= 0.
- When en = 1: phase counts 0, 1, 2, 3, 4, 0, 1, ... (phase <= 0 when phase was 4, otherwise phase + 1), and tick <= 1 exactly when phase was 4 before the edge, otherwise tick <= 0.
- When en = 0: phase holds and tick <= 0.
- So `tick` is a registered one-cycle pulse once every five enabled cycles.
