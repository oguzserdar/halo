module core_b89001 (
    input [3:0] word,
    output reg [1:0] count,
    output empty
);
  integer i;
  always @* begin
    count = 2'd0;
    for (i = 0; i < 4; i = i + 1)
      if (word[i]) count = i;
  end
  assign empty = (word == 4'd0);
endmodule
