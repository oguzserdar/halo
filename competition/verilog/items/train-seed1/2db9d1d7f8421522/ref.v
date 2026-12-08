module engine_434a83 (
    input [4:0] c,
    input [2:0] d,
    output reg [4:0] y
);
  integer i;
  reg fb;
  always @* begin
    y = c;
    for (i = 2; i >= 0; i = i - 1) begin
      fb = y[4] ^ d[i];
      y = {y[3:0], 1'b0};
      if (fb) y = y ^ 5'b01011;
    end
  end
endmodule
