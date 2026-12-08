Write a synthesizable Verilog module named `sat_counter4`.

Ports:
- input        clk
- input        rst
- input        en
- input        up
- output [3:0] count
- output       at_max
- output       at_min

Behaviour (all state changes on the rising edge of `clk`):
- `rst` is a synchronous, active-high reset: on a rising edge with rst = 1, count becomes 0.
- Otherwise, when en = 1, count increments if up = 1 and decrements if up = 0, but it saturates: it never goes above 15 or below 0.
- When en = 0 (and rst = 0) count holds its value.
- `at_max` is 1 exactly when count is 15, and `at_min` is 1 exactly when count is 0. They describe the current registered count.
