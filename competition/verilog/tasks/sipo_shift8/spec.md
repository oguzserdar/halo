Write a synthesizable Verilog module named `sipo_shift8`, a serial-in parallel-out shift register with a byte strobe.

Ports:
- input        clk
- input        rst
- input        en
- input        din
- output [7:0] q
- output       valid

Behaviour (all registers update on the rising edge of `clk`):
- `rst` (synchronous, active high) clears q to 0, clears an internal 3-bit count of accepted bits, and clears valid.
- When en = 1: q <= {q[6:0], din} (the newest bit enters at q[0]), the count of accepted bits advances modulo 8, and valid <= 1 if this was the 8th accepted bit since reset or since the last strobe (the count was 7 before the edge); otherwise valid <= 0.
- When en = 0: q and the count hold, and valid <= 0.
- So `valid` is a registered one-cycle strobe in the cycle after every 8th accepted bit, when q holds that whole byte.
