module block_e5756c (
    input [9:0] req,
    output reg [9:0] grant,
    output reg valid
);
  integer i;
  always @* begin
    grant = 10'd0;
    valid = 1'b0;
    for (i = 9; i >= 0; i = i - 1)
      if (req[i]) begin
        grant = 10'd0; grant[i] = 1'b1;
        valid = 1'b1;
      end
  end
endmodule
