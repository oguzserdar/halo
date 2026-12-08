module engine_094dc0 (
    input [8:0] x,
    output reg [3:0] y
);
  integer i;
  always @* begin
    y = 4'd9;
    for (i = 0; i < 9; i = i + 1)
      if (x[i]) y = 8 - i;
  end
endmodule
