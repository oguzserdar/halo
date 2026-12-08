module core_9cecaf (
    input [4:0] cur,
    input bits,
    output reg [4:0] nxt
);
  reg fb;
  always @* begin
    nxt = cur;
    begin
      fb = nxt[0] ^ bits;
      nxt = {1'b0, nxt[4:1]};
      if (fb) nxt = nxt ^ 5'b11000;
    end
  end
endmodule
