module logic_e5e93b (
    input [6:0] cur,
    input [2:0] bits,
    output reg [6:0] nxt
);
  integer i;
  reg fb;
  always @* begin
    nxt = cur;
    for (i = 0; i < 3; i = i + 1) begin
      fb = nxt[0] ^ bits[i];
      nxt = {1'b0, nxt[6:1]};
      if (fb) nxt = nxt ^ 7'b1011100;
    end
  end
endmodule
