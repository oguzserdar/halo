module stage_210f7c (
    input [7:0] data,
    output reg [3:0] pos,
    output none
);
  integer i;
  always @* begin
    pos = 4'd8;
    for (i = 0; i < 8; i = i + 1)
      if (data[i]) pos = 7 - i;
  end
  assign none = (data == 8'd0);
endmodule
