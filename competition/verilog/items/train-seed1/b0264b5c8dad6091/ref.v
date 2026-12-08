module cell_cd1cc4 (
    input [4:0] cur,
    input [3:0] bits,
    output reg [4:0] nxt
);
  integer i;
  reg fb;
  always @* begin
    nxt = cur;
    for (i = 3; i >= 0; i = i - 1) begin
      fb = nxt[4] ^ bits[i];
      nxt = {nxt[3:0], 1'b0};
      if (fb) nxt = nxt ^ 5'b01001;
    end
  end
endmodule
