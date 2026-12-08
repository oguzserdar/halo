module block_6abadf (
    input [3:0] x,
    output reg [1:0] pos,
    output reg any
);
  integer i;
  always @* begin
    pos = 2'd0;
    any = 1'b0;
    for (i = 0; i <= 3; i = i + 1)
      if (x[i]) begin
        pos = i;
        any = 1'b1;
      end
  end
endmodule
