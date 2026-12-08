module unit_a755e4 (
    input [5:0] din,
    output reg [5:0] y,
    output reg nz
);
  integer i;
  always @* begin
    y = 6'd0;
    nz = 1'b0;
    for (i = 0; i <= 5; i = i + 1)
      if (din[i]) begin
        y = 6'd0; y[i] = 1'b1;
        nz = 1'b1;
      end
  end
endmodule
