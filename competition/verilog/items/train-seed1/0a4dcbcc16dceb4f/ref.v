module cell_0da4a8 (
    input [4:0] req,
    output reg [2:0] idx,
    output reg valid
);
  integer i;
  always @* begin
    idx = 3'd0;
    valid = 1'b0;
    for (i = 4; i >= 0; i = i - 1)
      if (req[i]) begin
        idx = i;
        valid = 1'b1;
      end
  end
endmodule
