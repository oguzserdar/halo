module path_1b97c4 (
    input [8:0] x,
    output reg [8:0] sel,
    output reg any
);
  integer i;
  always @* begin
    sel = 9'd0;
    any = 1'b0;
    for (i = 0; i <= 8; i = i + 1)
      if (x[i]) begin
        sel = 9'd0; sel[i] = 1'b1;
        any = 1'b1;
      end
  end
endmodule
