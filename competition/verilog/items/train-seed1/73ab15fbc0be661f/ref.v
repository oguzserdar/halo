module stage_b78ef7 (
    input [6:0] cur,
    input [3:0] bits,
    output reg [6:0] nxt
);
  integer i;
  reg fb;
  always @* begin
    nxt = cur;
    for (i = 3; i >= 0; i = i - 1) begin
      fb = nxt[6] ^ bits[i];
      nxt = {nxt[5:0], 1'b0};
      if (fb) nxt = nxt ^ 7'b1000001;
    end
  end
endmodule
