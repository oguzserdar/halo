module logic_daf41f (
    input [5:0] data,
    output reg [2:0] pos,
    output none
);
  integer i;
  always @* begin
    pos = 3'd0;
    for (i = 0; i < 6; i = i + 1)
      if (data[i]) pos = i;
  end
  assign none = (data == 6'd0);
endmodule
