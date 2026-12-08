module block_66ab66 (
    input [5:0] a,
    output reg [2:0] q,
    output z
);
  integer i;
  always @* begin
    q = 3'd0;
    for (i = 5; i >= 0; i = i - 1)
      if (a[i]) q = i;
  end
  assign z = (a == 6'd0);
endmodule
