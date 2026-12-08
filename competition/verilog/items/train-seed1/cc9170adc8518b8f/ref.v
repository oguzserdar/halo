module unit_6d5640 (
    input [3:0] data,
    output reg [1:0] pos
);
  integer i;
  always @* begin
    pos = 2'd0;
    for (i = 0; i < 4; i = i + 1)
      if (data[i]) pos = i;
  end
endmodule
