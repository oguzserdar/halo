module block_379dd6 (
    input [4:0] x,
    output reg [2:0] pos,
    output reg any
);
  integer i;
  always @* begin
    pos = 3'd0;
    any = 1'b0;
    for (i = 0; i <= 4; i = i + 1)
      if (x[i]) begin
        pos = i;
        any = 1'b1;
      end
  end
endmodule
