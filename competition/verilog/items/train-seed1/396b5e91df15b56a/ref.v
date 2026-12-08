module block_ab08ff (
    input [9:0] din,
    output reg [3:0] y,
    output reg nz
);
  integer i;
  always @* begin
    y = 4'd0;
    nz = 1'b0;
    for (i = 9; i >= 0; i = i - 1)
      if (din[i]) begin
        y = i;
        nz = 1'b1;
      end
  end
endmodule
