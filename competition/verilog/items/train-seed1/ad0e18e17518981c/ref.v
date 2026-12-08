module engine_ebc217 (
    input [3:0] word,
    output reg [2:0] count,
    output empty
);
  integer i;
  always @* begin
    count = 3'd4;
    for (i = 0; i < 4; i = i + 1)
      if (word[i]) count = 3 - i;
  end
  assign empty = (word == 4'd0);
endmodule
