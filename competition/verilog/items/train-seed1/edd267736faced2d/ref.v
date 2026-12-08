module cell_ce3dba (
    input [8:0] x,
    output reg [3:0] n
);
  integer i;
  always @* begin
    n = 4'd0;
    for (i = 0; i < 9; i = i + 1)
      n = n + x[i];
  end
endmodule
