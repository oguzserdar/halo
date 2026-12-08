module path_7821d9 (
    input [6:0] din,
    output reg [2:0] y,
    output reg nz
);
  integer i;
  always @* begin
    y = 3'd0;
    nz = 1'b0;
    for (i = 0; i <= 6; i = i + 1)
      if (din[i]) begin
        y = i;
        nz = 1'b1;
      end
  end
endmodule
