module path_768ac1 (
    input [8:0] x,
    output reg [3:0] y
);
  integer i;
  always @* begin
    y = 4'd9;
    for (i = 8; i >= 0; i = i - 1)
      if (x[i]) y = i;
  end
endmodule
