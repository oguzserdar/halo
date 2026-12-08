Write a synthesizable Verilog module named `logic_410175`.

Ports:
- input        clk
- input         rst_n
- input         s_valid
- input         s_data
- input         m_ready
- output        s_ready
- output        m_valid
- output        m_data

Behaviour: a 1-entry first-in first-out buffer between a producer and a consumer using a valid/ready handshake, sequential on the rising edge of `clk`. A word moves when valid and ready are both 1 at a rising edge. Input side: `s_ready` is 1 exactly when the buffer is empty; at an edge where `s_valid` and `s_ready` are both 1, `s_data` is stored. Output side: `m_valid` is 1 exactly when the buffer holds a word, and `m_data` is the oldest word held; at an edge where `m_valid` and `m_ready` are both 1, that word leaves. With one entry a word never enters and leaves at the same edge: while a word is held `s_ready` is 0, also at the edge where that word leaves, so the next word can enter at the following edge at the earliest. While the buffer is empty `m_data` keeps the last word that left it (0 after reset). `rst_n` is a synchronous reset, active low: on a rising edge where it is active the buffer becomes empty.

Example: just after reset, (`s_valid`, `s_data`, `m_ready`) = (1, 1, 0), (1, 0, 0), (0, 0, 1), (1, 1, 1), (0, 0, 1), (0, 0, 0) at successive rising edges gives (`s_ready`, `m_valid`, `m_data`) = (0, 1, 1), (0, 1, 1), (1, 0, 1), (0, 1, 1), (1, 0, 1), (1, 0, 1) after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
