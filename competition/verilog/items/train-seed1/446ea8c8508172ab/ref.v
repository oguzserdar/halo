module cell_e285ee (
    input [5:0] cur,
    input bits,
    output reg [5:0] nxt
);
  reg fb;
  always @* begin
    nxt = cur;
    begin
      fb = nxt[5] ^ bits;
      nxt = {nxt[4:0], 1'b0};
      if (fb) nxt = nxt ^ 6'b000011;
    end
  end
endmodule
