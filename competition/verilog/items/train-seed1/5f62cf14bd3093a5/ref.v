module core_ca80b9 (
    input [6:0] a,
    output reg [2:0] q,
    output z
);
  integer i;
  always @* begin
    q = 3'd7;
    for (i = 0; i < 7; i = i + 1)
      if (a[i]) q = 6 - i;
  end
  assign z = (a == 7'd0);
endmodule
