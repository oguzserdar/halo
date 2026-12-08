module block_bee96e (
    input [3:0] a,
    output reg [1:0] enc,
    output reg v
);
  integer i;
  always @* begin
    enc = 2'd0;
    v = 1'b0;
    for (i = 3; i >= 0; i = i - 1)
      if (a[i]) begin
        enc = i;
        v = 1'b1;
      end
  end
endmodule
