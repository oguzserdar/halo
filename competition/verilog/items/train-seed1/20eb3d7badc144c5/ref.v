module path_a6174a (
    input [4:0] x,
    output reg [2:0] y,
    output zero
);
  integer i;
  always @* begin
    y = 3'd0;
    for (i = 0; i < 5; i = i + 1)
      if (x[i]) y = i;
  end
  assign zero = (x == 5'd0);
endmodule
