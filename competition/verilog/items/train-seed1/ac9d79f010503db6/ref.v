module path_8b53f4 (
    input [4:0] x,
    output reg [2:0] n
);
  integer i;
  always @* begin
    n = 3'd0;
    for (i = 0; i < 5; i = i + 1)
      n = n + x[i];
  end
endmodule
