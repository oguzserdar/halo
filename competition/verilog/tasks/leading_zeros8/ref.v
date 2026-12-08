module leading_zeros8 (
  input  [7:0] x,
  output reg [3:0] lz
);
  integer i;
  reg found;
  always @* begin
    lz = 4'd0;
    found = 1'b0;
    for (i = 7; i >= 0; i = i - 1) begin
      if (!found && !x[i]) lz = lz + 4'd1;
      else found = 1'b1;
    end
  end
endmodule
