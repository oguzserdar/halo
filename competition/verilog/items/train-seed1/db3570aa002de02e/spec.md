Write a synthesizable Verilog module named `logic_5308ef`.

Ports:
- input        clk
- input         rst
- input         in_valid
- input         in_data
- input         out_ready
- output        in_ready
- output        out_valid
- output        out_data

Behaviour: a 1-entry first-in first-out buffer between a producer and a consumer using a valid/ready handshake, sequential on the rising edge of `clk`. A word moves when valid and ready are both 1 at a rising edge. Input side: `in_ready` is 1 exactly when the buffer is empty; at an edge where `in_valid` and `in_ready` are both 1, `in_data` is stored. Output side: `out_valid` is 1 exactly when the buffer holds a word, and `out_data` is the oldest word held; at an edge where `out_valid` and `out_ready` are both 1, that word leaves. With one entry a word never enters and leaves at the same edge: while a word is held `in_ready` is 0, also at the edge where that word leaves, so the next word can enter at the following edge at the earliest. While the buffer is empty `out_data` keeps the last word that left it (0 after reset). `rst` is a synchronous reset, active high: on a rising edge where it is active the buffer becomes empty.

Example: just after reset, (`in_valid`, `in_data`, `out_ready`) = (1, 1, 0), (1, 0, 0), (0, 0, 1), (1, 1, 1), (0, 0, 1), (0, 0, 0) at successive rising edges gives (`in_ready`, `out_valid`, `out_data`) = (0, 1, 1), (0, 1, 1), (1, 0, 1), (0, 1, 1), (1, 0, 1), (1, 0, 1) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
