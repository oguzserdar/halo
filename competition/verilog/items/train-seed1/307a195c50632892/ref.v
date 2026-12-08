module logic_9f94e9 (
    input [5:0] cur,
    input [2:0] bits,
    output reg [5:0] nxt
);
  integer i;
  reg fb;
  always @* begin
    nxt = cur;
    for (i = 2; i >= 0; i = i - 1) begin
      fb = nxt[5] ^ bits[i];
      nxt = {nxt[4:0], 1'b0};
      if (fb) nxt = nxt ^ 6'b111101;
    end
  end
endmodule
