module core_58369f (
    input [3:0] req,
    output reg [3:0] grant,
    output reg valid
);
  integer i;
  always @* begin
    grant = 4'd0;
    valid = 1'b0;
    for (i = 0; i <= 3; i = i + 1)
      if (req[i]) begin
        grant = 4'd0; grant[i] = 1'b1;
        valid = 1'b1;
      end
  end
endmodule
