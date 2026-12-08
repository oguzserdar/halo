module stage_6952c3 (
    input [2:0] code,
    output reg [6:0] level
);
  integer i;
  always @* begin
    for (i = 0; i < 7; i = i + 1)
      level[i] = (code > i);
  end
endmodule
