module stage_11bdc8 (
    input [3:0] word,
    output reg [2:0] count
);
  integer i;
  always @* begin
    count = 3'd4;
    for (i = 3; i >= 0; i = i - 1)
      if (word[i]) count = i;
  end
endmodule
