module engine_0bf49e (
    input [7:0] c,
    input d,
    output reg [7:0] y
);
  reg fb;
  always @* begin
    y = c;
    begin
      fb = y[0] ^ d;
      y = {1'b0, y[7:1]};
      if (fb) y = y ^ 8'b10011011;
    end
  end
endmodule
