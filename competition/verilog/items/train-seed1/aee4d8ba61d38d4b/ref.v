module engine_7030f5 (
    input [6:0] data,
    output reg [2:0] pos,
    output none
);
  integer i;
  always @* begin
    pos = 3'd7;
    for (i = 6; i >= 0; i = i - 1)
      if (data[i]) pos = i;
  end
  assign none = (data == 7'd0);
endmodule
