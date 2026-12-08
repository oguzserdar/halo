module unit_c2509c (
    input [7:0] x,
    output reg [2:0] y,
    output zero
);
  integer i;
  always @* begin
    y = 3'd0;
    for (i = 0; i < 8; i = i + 1)
      if (x[i]) y = i;
  end
  assign zero = (x == 8'd0);
endmodule
