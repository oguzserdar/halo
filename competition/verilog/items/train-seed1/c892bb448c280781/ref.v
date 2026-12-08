module logic_e3021e (
    input [3:0] x,
    output reg [1:0] y,
    output zero
);
  integer i;
  always @* begin
    y = 2'd0;
    for (i = 3; i >= 0; i = i - 1)
      if (x[i]) y = i;
  end
  assign zero = (x == 4'd0);
endmodule
