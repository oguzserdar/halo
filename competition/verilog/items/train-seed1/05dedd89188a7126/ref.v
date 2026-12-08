module cell_09a7a4 (
    input [6:0] word,
    output reg [2:0] count
);
  integer i;
  always @* begin
    count = 3'd0;
    for (i = 0; i < 7; i = i + 1)
      if (word[i]) count = i;
  end
endmodule
