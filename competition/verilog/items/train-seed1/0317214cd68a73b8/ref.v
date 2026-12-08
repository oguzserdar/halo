module cell_eb4280 (
    input [6:0] c,
    input d,
    output reg [6:0] y
);
  reg fb;
  always @* begin
    y = c;
    begin
      fb = y[6] ^ d;
      y = {y[5:0], 1'b0};
      if (fb) y = y ^ 7'b1111101;
    end
  end
endmodule
