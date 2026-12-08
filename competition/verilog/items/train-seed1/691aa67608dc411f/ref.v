module unit_8085c4 (
    input [9:0] a,
    output reg [3:0] y
);
  integer i;
  always @* begin
    y = 4'd0;
    for (i = 0; i < 10; i = i + 1)
      y = y + a[i];
  end
endmodule
