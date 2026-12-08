module stage_d8bac5 (
    input clk,
    input rst,
    input en,
    output reg [7:0] q
);
  wire fb = q[4] ^ q[7];
  always @(posedge clk) begin
    if (rst) q <= 8'd241;
    else if (en) q <= {q[6:0], fb};
  end
endmodule
