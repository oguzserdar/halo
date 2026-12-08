module logic_ee7d61 (
    input [4:0] din,
    output reg [4:0] y,
    output reg nz
);
  integer i;
  always @* begin
    y = 5'd0;
    nz = 1'b0;
    for (i = 4; i >= 0; i = i - 1)
      if (din[i]) begin
        y = 5'd0; y[i] = 1'b1;
        nz = 1'b1;
      end
  end
endmodule
