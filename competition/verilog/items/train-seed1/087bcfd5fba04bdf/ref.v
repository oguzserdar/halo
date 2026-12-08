module unit_edb589 (
    input [3:0] word,
    output reg [1:0] count
);
  integer i;
  always @* begin
    count = 2'd0;
    for (i = 3; i >= 0; i = i - 1)
      if (word[i]) count = i;
  end
endmodule
