module unit_9263a2 (
    input [5:0] c,
    input [2:0] d,
    output reg [5:0] y
);
  integer i;
  reg fb;
  always @* begin
    y = c;
    for (i = 0; i < 3; i = i + 1) begin
      fb = y[0] ^ d[i];
      y = {1'b0, y[5:1]};
      if (fb) y = y ^ 6'b111111;
    end
  end
endmodule
