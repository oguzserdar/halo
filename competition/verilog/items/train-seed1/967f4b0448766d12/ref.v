module block_b103bc (
    input [8:0] data,
    output reg [3:0] pos
);
  integer i;
  always @* begin
    pos = 4'd0;
    for (i = 0; i < 9; i = i + 1)
      if (data[i]) pos = i;
  end
endmodule
