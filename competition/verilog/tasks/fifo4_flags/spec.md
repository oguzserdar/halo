Write a synthesizable Verilog module named `fifo4_flags`. It is the occupancy tracker of a 4-entry FIFO (no data path).

Ports:
- input        clk
- input        rst
- input        push
- input        pop
- output [2:0] count
- output       full
- output       empty

Behaviour (all state changes on the rising edge of `clk`):
- `rst` is synchronous and active high: count becomes 0.
- Otherwise a push is accepted only if the FIFO is not full (count < 4), and a pop is accepted only if it is not empty (count > 0). Both conditions are judged on the count before the edge. count changes by (+1 for an accepted push) and (-1 for an accepted pop). So push and pop together on an empty FIFO leave count = 1, on a full FIFO leave count = 3, and otherwise leave it unchanged.
- `full` is 1 exactly when count == 4 and `empty` is 1 exactly when count == 0, describing the current registered count.
