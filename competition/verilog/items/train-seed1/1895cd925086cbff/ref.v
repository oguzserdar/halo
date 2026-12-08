module cell_4aa5ba (
    input [1:0] x,
    input en_n,
    output reg [3:0] y
);
  always @* begin
    y = 4'd0;
    if (!en_n) y[x] = 1'b1;
  end
endmodule
