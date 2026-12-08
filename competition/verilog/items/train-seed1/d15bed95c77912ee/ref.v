module logic_7c9480 (
    input [4:0] c,
    input [2:0] d,
    output reg [4:0] y
);
  integer i;
  reg fb;
  always @* begin
    y = c;
    for (i = 0; i < 3; i = i + 1) begin
      fb = y[0] ^ d[i];
      y = {1'b0, y[4:1]};
      if (fb) y = y ^ 5'b11001;
    end
  end
endmodule
