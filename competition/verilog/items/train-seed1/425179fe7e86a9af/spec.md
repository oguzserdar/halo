Write a synthesizable Verilog module named `engine_b4475d`.

Ports:
- input        clk
- input         rst_n
- input         s_valid
- input  [1:0]  s_data
- input         m_ready
- output        s_ready
- output        m_valid
- output [1:0]  m_data

Sequential circuit (rising edge of `clk`, synchronous controls). It is a register stage of 1 word(s) of 2 bits with valid/ready flow control on both sides. `s_ready` = 1 when there is room (no word held); `m_valid` = 1 when at least one word is held, with the oldest on `m_data`. At each edge: if `m_valid` and `m_ready` are 1 the oldest word is removed; if `s_valid` and `s_ready` are 1, `s_data` is appended. With one entry a word never enters and leaves at the same edge: while a word is held `s_ready` is 0, also at the edge where that word leaves, so the next word can enter at the following edge at the earliest. All outputs depend only on the contents after the latest edge (no combinational path from any input). While the buffer is empty `m_data` keeps the last word that left it (0 after reset). Reset `rst_n` (synchronous, active low) empties the buffer.

Example: just after reset, (`s_valid`, `s_data`, `m_ready`) = (1, 1, 0), (1, 2, 0), (0, 0, 1), (1, 3, 1), (0, 0, 1), (0, 0, 0) at successive rising edges gives (`s_ready`, `m_valid`, `m_data`) = (0, 1, 1), (0, 1, 1), (1, 0, 1), (0, 1, 3), (1, 0, 3), (1, 0, 3) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
