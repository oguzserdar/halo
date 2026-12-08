module path_5d38cb (
    input clk,
    input rst,
    input en,
    output reg [6:0] q
);
  wire fb = q[1] ^ q[6];
  always @(posedge clk) begin
    if (rst) q <= 7'd81;
    else if (en) q <= {q[5:0], fb};
  end
endmodule
