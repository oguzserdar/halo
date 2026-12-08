module block_567b25 (
    input [5:0] word,
    output reg [2:0] count
);
  integer i;
  always @* begin
    count = 3'd6;
    for (i = 0; i < 6; i = i + 1)
      if (word[i]) count = 5 - i;
  end
endmodule
