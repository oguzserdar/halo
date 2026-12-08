Write a synthesizable Verilog module named `path_5be0d3`.

Ports:
- input        clk
- input         rst
- input         iv
- input         id
- input         ordy
- output        irdy
- output        ov
- output        od

Sequential circuit (rising edge of `clk`, synchronous controls). It is a register stage of 2 word(s) of 1 bits with valid/ready flow control on both sides. `irdy` = 1 when there is room (fewer than 2 words held); `ov` = 1 when at least one word is held, with the oldest on `od`. At each edge: if `ov` and `ordy` are 1 the oldest word is removed; if `iv` and `irdy` are 1, `id` is appended. Both moves can happen at the same edge, but `irdy` depends only on how many words are held before the edge, never on `ordy`. All outputs depend only on the contents after the latest edge (no combinational path from any input). While the buffer is empty `od` keeps the last word that left it (0 after reset). Reset `rst` (synchronous, active high) empties the buffer.

Example: just after reset, (`iv`, `id`, `ordy`) = (1, 1, 0), (1, 0, 0), (0, 0, 1), (1, 1, 1), (0, 0, 1), (0, 0, 0) at successive rising edges gives (`irdy`, `ov`, `od`) = (1, 1, 1), (0, 1, 1), (1, 1, 0), (1, 1, 1), (1, 0, 1), (1, 0, 1) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
