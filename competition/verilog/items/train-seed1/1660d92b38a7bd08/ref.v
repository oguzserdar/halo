module path_08dfea (
    input [7:0] a,
    output reg [7:0] q,
    output reg v
);
  integer i;
  always @* begin
    q = 8'd0;
    v = 1'b0;
    for (i = 0; i <= 7; i = i + 1)
      if (a[i]) begin
        q = 8'd0; q[i] = 1'b1;
        v = 1'b1;
      end
  end
endmodule
