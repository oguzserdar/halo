module engine_941458 (
    input [6:0] x,
    output reg [6:0] sel,
    output reg any
);
  integer i;
  always @* begin
    sel = 7'd0;
    any = 1'b0;
    for (i = 6; i >= 0; i = i - 1)
      if (x[i]) begin
        sel = 7'd0; sel[i] = 1'b1;
        any = 1'b1;
      end
  end
endmodule
