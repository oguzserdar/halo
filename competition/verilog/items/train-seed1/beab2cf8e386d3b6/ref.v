module block_4d87d4 (
    input [6:0] c,
    input [2:0] d,
    output reg [6:0] y
);
  integer i;
  reg fb;
  always @* begin
    y = c;
    for (i = 2; i >= 0; i = i - 1) begin
      fb = y[6] ^ d[i];
      y = {y[5:0], 1'b0};
      if (fb) y = y ^ 7'b1011011;
    end
  end
endmodule
