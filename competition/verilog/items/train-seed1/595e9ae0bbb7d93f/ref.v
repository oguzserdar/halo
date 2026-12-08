module logic_73bd4d (
    input [6:0] x,
    output reg [2:0] n
);
  integer i;
  always @* begin
    n = 3'd0;
    for (i = 0; i < 7; i = i + 1)
      n = n + x[i];
  end
endmodule
