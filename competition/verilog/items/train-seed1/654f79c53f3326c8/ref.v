module engine_dc6841 (
    input [4:0] c,
    input d,
    output reg [4:0] y
);
  reg fb;
  always @* begin
    y = c;
    begin
      fb = y[0] ^ d;
      y = {1'b0, y[4:1]};
      if (fb) y = y ^ 5'b10011;
    end
  end
endmodule
