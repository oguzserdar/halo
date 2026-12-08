module unit_b0ee4c (
    input [4:0] a,
    output reg [2:0] y
);
  integer i;
  always @* begin
    y = 3'd0;
    for (i = 0; i < 5; i = i + 1)
      y = y + !a[i];
  end
endmodule
