module stage_bf00d3 (
    input [6:0] word,
    output reg [2:0] count,
    output empty
);
  integer i;
  always @* begin
    count = 3'd0;
    for (i = 0; i < 7; i = i + 1)
      if (word[i]) count = i;
  end
  assign empty = (word == 7'd0);
endmodule
