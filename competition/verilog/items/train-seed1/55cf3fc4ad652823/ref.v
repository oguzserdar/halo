module cell_c30693 (
    input [3:0] a,
    output reg [3:0] q,
    output reg v
);
  integer i;
  always @* begin
    q = 4'd0;
    v = 1'b0;
    for (i = 3; i >= 0; i = i - 1)
      if (a[i]) begin
        q = 4'd0; q[i] = 1'b1;
        v = 1'b1;
      end
  end
endmodule
