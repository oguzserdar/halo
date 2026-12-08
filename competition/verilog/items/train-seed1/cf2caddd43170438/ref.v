module stage_30169e (
    input [7:0] cur,
    input [3:0] bits,
    output reg [7:0] nxt
);
  integer i;
  reg fb;
  always @* begin
    nxt = cur;
    for (i = 3; i >= 0; i = i - 1) begin
      fb = nxt[7] ^ bits[i];
      nxt = {nxt[6:0], 1'b0};
      if (fb) nxt = nxt ^ 8'b11100111;
    end
  end
endmodule
