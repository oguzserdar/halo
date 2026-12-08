module core_b72ecc (
    input [3:0] data,
    output reg [2:0] pos,
    output none
);
  integer i;
  always @* begin
    pos = 3'd4;
    for (i = 3; i >= 0; i = i - 1)
      if (data[i]) pos = i;
  end
  assign none = (data == 4'd0);
endmodule
