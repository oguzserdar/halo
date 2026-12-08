Write a synthesizable Verilog module named `cell_930bd6`.

Ports:
- input        clk
- input         rst_n
- input         up_vld
- input         up_dat
- input         dn_rdy
- output        up_rdy
- output        dn_vld
- output        dn_dat

Behaviour: a 1-entry first-in first-out buffer between a producer and a consumer using a valid/ready handshake, sequential on the rising edge of `clk`. A word moves when valid and ready are both 1 at a rising edge. Input side: `up_rdy` is 1 exactly when the buffer is empty; at an edge where `up_vld` and `up_rdy` are both 1, `up_dat` is stored. Output side: `dn_vld` is 1 exactly when the buffer holds a word, and `dn_dat` is the oldest word held; at an edge where `dn_vld` and `dn_rdy` are both 1, that word leaves. With one entry a word never enters and leaves at the same edge: while a word is held `up_rdy` is 0, also at the edge where that word leaves, so the next word can enter at the following edge at the earliest. While the buffer is empty `dn_dat` is 0. `rst_n` is a synchronous reset, active low: on a rising edge where it is active the buffer becomes empty.

Example: just after reset, (`up_vld`, `up_dat`, `dn_rdy`) = (1, 1, 0), (1, 0, 0), (0, 0, 1), (1, 1, 1), (0, 0, 1), (0, 0, 0) at successive rising edges gives (`up_rdy`, `dn_vld`, `dn_dat`) = (0, 1, 1), (0, 1, 1), (1, 0, 0), (0, 1, 1), (1, 0, 0), (1, 0, 0) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
