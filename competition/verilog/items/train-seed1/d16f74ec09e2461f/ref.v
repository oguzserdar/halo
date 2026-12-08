module unit_2d5e39 (
    input [5:0] a,
    output reg [2:0] enc,
    output reg v
);
  integer i;
  always @* begin
    enc = 3'd0;
    v = 1'b0;
    for (i = 5; i >= 0; i = i - 1)
      if (a[i]) begin
        enc = i;
        v = 1'b1;
      end
  end
endmodule
