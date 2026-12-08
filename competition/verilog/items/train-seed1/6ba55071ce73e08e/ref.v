module path_9a6148 (
    input [5:0] c,
    input [2:0] d,
    output reg [5:0] y
);
  integer i;
  reg fb;
  always @* begin
    y = c;
    for (i = 2; i >= 0; i = i - 1) begin
      fb = y[5] ^ d[i];
      y = {y[4:0], 1'b0};
      if (fb) y = y ^ 6'b001011;
    end
  end
endmodule
