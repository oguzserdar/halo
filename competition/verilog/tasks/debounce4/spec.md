Write a synthesizable Verilog module named `debounce4`.

Ports:
- input  clk
- input  rst
- input  noisy
- output clean

Behaviour (all registers update on the rising edge of `clk`). The module keeps a register `clean` and a small counter of consecutive disagreeing samples.
- `rst` (synchronous, active high): clean <= 0 and the counter <= 0.
- At each rising edge with rst = 0:
  - if noisy equals clean, the counter resets to 0;
  - otherwise, if this is the 4th consecutive rising edge at which noisy has differed from clean (the counter was 3), clean <= noisy and the counter resets to 0;
  - otherwise the counter increments.
- So `clean` changes only after `noisy` has disagreed with it on 4 consecutive rising edges, and it changes at the 4th one. `clean` is a register output.
