module cell_f4918e (
    input [5:0] req,
    output reg [5:0] grant,
    output reg valid
);
  integer i;
  always @* begin
    grant = 6'd0;
    valid = 1'b0;
    for (i = 5; i >= 0; i = i - 1)
      if (req[i]) begin
        grant = 6'd0; grant[i] = 1'b1;
        valid = 1'b1;
      end
  end
endmodule
