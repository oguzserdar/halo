module block_556f4b (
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
      if (fb) y = y ^ 7'b1001111;
    end
  end
endmodule
