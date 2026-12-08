module block_f93a2b (
    input [5:0] cur,
    input [3:0] bits,
    output reg [5:0] nxt
);
  integer i;
  reg fb;
  always @* begin
    nxt = cur;
    for (i = 0; i < 4; i = i + 1) begin
      fb = nxt[0] ^ bits[i];
      nxt = {1'b0, nxt[5:1]};
      if (fb) nxt = nxt ^ 6'b100000;
    end
  end
endmodule
