module block_38e128 (
    input [7:0] cur,
    input [1:0] bits,
    output reg [7:0] nxt
);
  integer i;
  reg fb;
  always @* begin
    nxt = cur;
    for (i = 1; i >= 0; i = i - 1) begin
      fb = nxt[7] ^ bits[i];
      nxt = {nxt[6:0], 1'b0};
      if (fb) nxt = nxt ^ 8'b01010001;
    end
  end
endmodule
