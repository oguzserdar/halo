module stage_145551 (
    input [1:0] code,
    output reg [2:0] level
);
  integer i;
  always @* begin
    for (i = 0; i < 3; i = i + 1)
      level[i] = (code > i);
  end
endmodule
