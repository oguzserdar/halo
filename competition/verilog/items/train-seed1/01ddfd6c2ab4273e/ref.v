module path_86feae (
    input [5:0] word,
    output reg [2:0] count
);
  integer i;
  always @* begin
    count = 3'd6;
    for (i = 5; i >= 0; i = i - 1)
      if (word[i]) count = i;
  end
endmodule
