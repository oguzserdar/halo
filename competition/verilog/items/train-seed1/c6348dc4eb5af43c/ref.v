module stage_b3361f (
    input [3:0] a,
    output reg [2:0] q
);
  integer i;
  always @* begin
    q = 3'd4;
    for (i = 0; i < 4; i = i + 1)
      if (a[i]) q = 3 - i;
  end
endmodule
