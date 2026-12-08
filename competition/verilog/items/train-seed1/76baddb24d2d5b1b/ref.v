module logic_62172f (
    input [8:0] a,
    output reg [3:0] enc,
    output reg v
);
  integer i;
  always @* begin
    enc = 4'd0;
    v = 1'b0;
    for (i = 0; i <= 8; i = i + 1)
      if (a[i]) begin
        enc = i;
        v = 1'b1;
      end
  end
endmodule
