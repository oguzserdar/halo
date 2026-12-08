module path_d0b41c (
    input [6:0] c,
    input [2:0] d,
    output reg [6:0] y
);
  integer i;
  reg fb;
  always @* begin
    y = c;
    for (i = 0; i < 3; i = i + 1) begin
      fb = y[0] ^ d[i];
      y = {1'b0, y[6:1]};
      if (fb) y = y ^ 7'b1001001;
    end
  end
endmodule
