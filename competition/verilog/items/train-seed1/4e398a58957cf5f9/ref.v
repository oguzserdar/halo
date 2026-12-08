module engine_7a08a4 (
    input [6:0] word,
    output reg [2:0] count
);
  integer i;
  always @* begin
    count = 3'd7;
    for (i = 0; i < 7; i = i + 1)
      if (word[i]) count = 6 - i;
  end
endmodule
