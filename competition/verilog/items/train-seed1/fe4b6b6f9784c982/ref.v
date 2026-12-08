module path_d738d4 (
    input [3:0] data,
    output reg [2:0] count
);
  integer i;
  always @* begin
    count = 3'd0;
    for (i = 0; i < 4; i = i + 1)
      count = count + data[i];
  end
endmodule
