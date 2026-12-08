module block_c4a9d5 (
    input [5:0] x,
    output reg [2:0] n
);
  integer i;
  always @* begin
    n = 3'd0;
    for (i = 0; i < 6; i = i + 1)
      n = n + x[i];
  end
endmodule
