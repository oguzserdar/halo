module logic_a43775 (
    input [6:0] data,
    output reg [2:0] count
);
  integer i;
  always @* begin
    count = 3'd0;
    for (i = 0; i < 7; i = i + 1)
      count = count + !data[i];
  end
endmodule
