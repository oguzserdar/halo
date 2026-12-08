module unit_a451a3 (
    input [9:0] a,
    output reg [3:0] q
);
  integer i;
  always @* begin
    q = 4'd10;
    for (i = 9; i >= 0; i = i - 1)
      if (a[i]) q = i;
  end
endmodule
