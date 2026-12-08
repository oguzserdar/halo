module unit_326df0 (
    input [3:0] a,
    output reg [2:0] y
);
  integer i;
  always @* begin
    y = 3'd0;
    for (i = 0; i < 4; i = i + 1)
      y = y + !a[i];
  end
endmodule
