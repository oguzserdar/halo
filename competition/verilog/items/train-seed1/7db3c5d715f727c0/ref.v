module core_179e9f (
    input [7:0] cur,
    input [1:0] bits,
    output reg [7:0] nxt
);
  integer i;
  reg fb;
  always @* begin
    nxt = cur;
    for (i = 0; i < 2; i = i + 1) begin
      fb = nxt[0] ^ bits[i];
      nxt = {1'b0, nxt[7:1]};
      if (fb) nxt = nxt ^ 8'b10101001;
    end
  end
endmodule
