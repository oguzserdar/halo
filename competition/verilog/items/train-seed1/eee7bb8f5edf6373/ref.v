module unit_667444 (
    input [9:0] a,
    output reg [3:0] q,
    output z
);
  integer i;
  always @* begin
    q = 4'd10;
    for (i = 0; i < 10; i = i + 1)
      if (a[i]) q = 9 - i;
  end
  assign z = (a == 10'd0);
endmodule
