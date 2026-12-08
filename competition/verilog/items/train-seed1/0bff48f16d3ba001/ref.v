module core_a911bc (
    input [7:0] din,
    output reg [2:0] y,
    output reg nz
);
  integer i;
  always @* begin
    y = 3'd0;
    nz = 1'b0;
    for (i = 0; i <= 7; i = i + 1)
      if (din[i]) begin
        y = i;
        nz = 1'b1;
      end
  end
endmodule
