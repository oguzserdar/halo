Write a synthesizable Verilog module named `unit_c295a1`.

Ports:
- input        clk
- input        reset_n
- input        din
- output       found

Build a detector for the serial bit pattern 101000 (6 bits, first-received bit on the left). The input `din` is sampled on every rising edge of `clk`; the registered output `found` is 1 for one clock after an edge at which the last 6 eligible bits spell the pattern, and 0 otherwise. Only bits received after the last reset and after the last match are eligible: once a match is reported, the bits that formed it are discarded, so matches never overlap. Reset `reset_n` is synchronous and active low; it clears `found`, and bits received before it are never eligible. Example, starting right after a reset edge: input bits 1 0 1 0 0 0 1 0 1 0 0 0 1 0 1 0 0 0 on successive edges give the output 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
