module path_f7e208 (
    input [5:0] req,
    output reg [2:0] idx,
    output reg valid
);
  integer i;
  always @* begin
    idx = 3'd0;
    valid = 1'b0;
    for (i = 0; i <= 5; i = i + 1)
      if (req[i]) begin
        idx = i;
        valid = 1'b1;
      end
  end
endmodule
