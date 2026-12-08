module block_bf9019 (
    input [4:0] cur,
    input [2:0] bits,
    output reg [4:0] nxt
);
  integer i;
  reg fb;
  always @* begin
    nxt = cur;
    for (i = 0; i < 3; i = i + 1) begin
      fb = nxt[0] ^ bits[i];
      nxt = {1'b0, nxt[4:1]};
      if (fb) nxt = nxt ^ 5'b11111;
    end
  end
endmodule
