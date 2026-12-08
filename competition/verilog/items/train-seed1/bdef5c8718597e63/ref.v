module block_b36fd1 (
    input [6:0] c,
    input [1:0] d,
    output reg [6:0] y
);
  integer i;
  reg fb;
  always @* begin
    y = c;
    for (i = 0; i < 2; i = i + 1) begin
      fb = y[0] ^ d[i];
      y = {1'b0, y[6:1]};
      if (fb) y = y ^ 7'b1111101;
    end
  end
endmodule
