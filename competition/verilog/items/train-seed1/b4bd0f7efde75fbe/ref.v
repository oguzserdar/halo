module core_3abc02 (
    input [8:0] req,
    output reg [3:0] idx,
    output reg valid
);
  integer i;
  always @* begin
    idx = 4'd0;
    valid = 1'b0;
    for (i = 8; i >= 0; i = i - 1)
      if (req[i]) begin
        idx = i;
        valid = 1'b1;
      end
  end
endmodule
