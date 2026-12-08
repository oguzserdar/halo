module cell_36a84e (
    input [9:0] x,
    output reg [9:0] sel,
    output reg any
);
  integer i;
  always @* begin
    sel = 10'd0;
    any = 1'b0;
    for (i = 0; i <= 9; i = i + 1)
      if (x[i]) begin
        sel = 10'd0; sel[i] = 1'b1;
        any = 1'b1;
      end
  end
endmodule
