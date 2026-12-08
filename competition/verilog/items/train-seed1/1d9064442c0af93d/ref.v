module unit_0e56b4 (
    input [2:0] x,
    input en,
    output reg [7:0] y
);
  always @* begin
    y = 8'd0;
    if (en) y[x] = 1'b1;
  end
endmodule
