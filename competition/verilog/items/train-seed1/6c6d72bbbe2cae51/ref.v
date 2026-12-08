module logic_b5b1d8 (
    input [6:0] a,
    output reg [2:0] enc,
    output reg v
);
  integer i;
  always @* begin
    enc = 3'd0;
    v = 1'b0;
    for (i = 6; i >= 0; i = i - 1)
      if (a[i]) begin
        enc = i;
        v = 1'b1;
      end
  end
endmodule
